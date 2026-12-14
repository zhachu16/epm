"""Round 11 fitted models: walk-forward on the tuning period, one target per horizon.

Features: the ranked raw signals of fc/features_tuning.json (built through the harness). Target:
rank of the h-session return across the basket. Expanding window, 6 quarterly test folds
2023 Q3 .. 2024 Q4; a training date is used only if its h-session return ended before the
fold's first date. Out-of-fold forecasts are beta-neutralised, standardised and scored with the
harness's scoring functions. Nothing after trained_through is loaded.
"""
import json
import sys
import time

import numpy as np

import scan
from build_features import FEATURES

harness = scan.harness
HORIZONS = [1, 5, 10, 21, 42, 63]
LSTM_HORIZONS = [5, 21, 63]
FOLD_STARTS = ["2023-07-01", "2023-10-01", "2024-01-01", "2024-04-01", "2024-07-01", "2024-10-01", "2025-01-01"]
SEQ = 63


def load():
    dataset = scan.backtest.tuning_view(scan.backtest.load_dataset("data.json"), scan.TRAINED_THROUGH)
    panel = json.load(open("fc/features_tuning.json"))
    dates = sorted(d for d, row in panel[FEATURES[0]].items() if row)
    symbols = sorted({s for d in dates for s in panel[FEATURES[0]][d]})
    x = np.full((len(dates), len(symbols), len(FEATURES)), np.nan)
    col = {s: j for j, s in enumerate(symbols)}
    for k, name in enumerate(FEATURES):
        for i, d in enumerate(dates):
            for s, v in panel[name][d].items():
                x[i, col[s], k] = v * 100.0  # back to rank units, -0.5 .. 0.5
    return dataset, dates, symbols, x


def rank_rows(values):
    """Per row: (rank / (n - 1)) - 0.5 over the finite entries, NaN elsewhere."""
    out = np.full(values.shape, np.nan)
    for i, row in enumerate(values):
        ok = np.isfinite(row)
        n = int(ok.sum())
        if n >= 10:
            order = np.argsort(np.argsort(row[ok], kind="mergesort"), kind="mergesort")
            out[i, ok] = order / (n - 1.0) - 0.5
    return out


def targets(dataset, dates, symbols, horizon):
    fwd = dataset.forward_returns(horizon)
    rows = [dataset._index[d] for d in dates]
    cols = [dataset._column[s] for s in symbols]
    return rank_rows(fwd[np.ix_(rows, cols)])


def lstm_inputs(dataset, dates, symbols):
    """Three channels per day, each standardised across the basket that day: daily return,
    ln(high-low range / close), ln(volume / mean volume of the 63 sessions before)."""
    cols = [dataset._column[s] for s in symbols]
    close = dataset.closes[:, cols]
    high, low, vol = (dataset.features[k][:, cols] for k in ("highs", "lows", "volumes"))
    ret = np.full(close.shape, np.nan)
    ret[1:] = close[1:] / close[:-1] - 1.0
    rng = np.log((high - low) / close)
    rng[~np.isfinite(rng)] = np.nan
    vol = np.where(vol > 0, vol, np.nan)
    base = np.full(vol.shape, np.nan)
    csum = np.nancumsum(vol, axis=0)
    base[63:] = (csum[62:-1] - np.vstack([np.zeros((1, vol.shape[1])), csum[:-64]])) / 63.0
    rel = np.log(vol / base)

    def zrow(m):
        mu = np.nanmean(m, axis=1, keepdims=True)
        sd = np.nanstd(m, axis=1, keepdims=True)
        return np.clip((m - mu) / np.where(sd > 0, sd, np.nan), -5, 5)

    with np.errstate(all="ignore"):
        chan = np.stack([zrow(ret), zrow(rng), zrow(rel)], axis=-1)  # T x N x 3
    rows = [dataset._index[d] for d in dates]
    seq = np.stack([chan[r - SEQ + 1:r + 1] for r in rows])  # D x SEQ x N x 3
    return np.transpose(seq, (0, 2, 1, 3)).astype(np.float32)  # D x N x SEQ x 3


def fit_ridge(x, y, lam=100.0):
    xa = np.column_stack([np.ones(len(x)), x])
    penalty = lam * np.eye(xa.shape[1])
    penalty[0, 0] = 0.0
    w = np.linalg.solve(xa.T @ xa + penalty, xa.T @ y)
    return lambda q: np.column_stack([np.ones(len(q)), q]) @ w


def fit_xgb(x, y, depth):
    import xgboost as xgb

    booster = xgb.train({"eta": 0.05, "max_depth": depth, "subsample": 0.7, "nthread": 4, "seed": 0,
                         "objective": "reg:squarederror"}, xgb.DMatrix(x, label=y), num_boost_round=150)
    return lambda q: booster.predict(xgb.DMatrix(q))


def fit_lstm(seq, y, seed, hidden=16, epochs=6, batch=512, lr=2e-3):
    import jax
    import jax.numpy as jnp
    import optax

    key = jax.random.PRNGKey(seed)
    k1, k2, k3 = jax.random.split(key, 3)
    params = {"wx": jax.random.normal(k1, (3, 4 * hidden)) * 0.3, "wh": jax.random.normal(k2, (hidden, 4 * hidden)) * 0.1,
              "b": jnp.zeros(4 * hidden).at[hidden:2 * hidden].set(1.0), "w": jax.random.normal(k3, (hidden,)) * 0.1,
              "c": jnp.zeros(())}

    def forward(p, s):  # s: B x SEQ x 3
        def step(carry, xt):
            h, c = carry
            g = xt @ p["wx"] + h @ p["wh"] + p["b"]
            i, f, o, u = jnp.split(g, 4, axis=-1)
            c = jax.nn.sigmoid(f) * c + jax.nn.sigmoid(i) * jnp.tanh(u)
            h = jax.nn.sigmoid(o) * jnp.tanh(c)
            return (h, c), None

        zero = jnp.zeros((s.shape[0], hidden))
        (h, _), _ = jax.lax.scan(step, (zero, zero), jnp.swapaxes(s, 0, 1))
        return h @ p["w"] + p["c"]

    opt = optax.adam(lr)
    state = opt.init(params)

    @jax.jit
    def update(p, st, s, t):
        loss, grads = jax.value_and_grad(lambda q: jnp.mean((forward(q, s) - t) ** 2))(p)
        upd, st = opt.update(grads, st)
        return optax.apply_updates(p, upd), st, loss

    rng = np.random.default_rng(seed)
    n = len(seq)
    for _ in range(epochs):
        order = rng.permutation(n)
        for a in range(0, n - batch + 1, batch):
            idx = order[a:a + batch]
            params, state, _ = update(params, state, seq[idx], y[idx])
    predict = jax.jit(forward)
    return (lambda q: np.concatenate([np.asarray(predict(params, q[a:a + 4096])) for a in range(0, len(q), 4096)])), params


def neutral_z(pred, beta):
    """Per date: residual on [1, beta], over its std, clipped at 3, times 0.01."""
    out = np.full(pred.shape, np.nan)
    for i in range(len(pred)):
        ok = np.isfinite(pred[i]) & np.isfinite(beta[i])
        if ok.sum() < 10:
            continue
        a = np.column_stack([np.ones(ok.sum()), beta[i, ok]])
        resid = pred[i, ok] - a @ np.linalg.lstsq(a, pred[i, ok], rcond=None)[0]
        sd = resid.std()
        if sd > 1e-12:
            out[i, ok] = np.clip(resid / sd, -3, 3) * 0.01
    return out


def score(dataset, dates, symbols, values, horizon, folds):
    forecasts = {d: {s: float(v) for s, v in zip(symbols, row) if np.isfinite(v)} for d, row in zip(dates, values)}
    forecasts = {d: row for d, row in forecasts.items() if row}
    sessions = [s for s in dataset.matured(dataset.forecast_sessions(), horizon) if s in forecasts]
    pairs = harness.collect_pairs(dataset, forecasts, sessions, horizon)
    stats = harness.score_pairs(pairs, horizon, dataset._index)
    per_fold = []
    for a, b in folds:
        part = [p for p in pairs if a <= p[0] < b]
        per_fold.append(harness.score_pairs(part)["corr"] if len({p[0] for p in part}) >= 5 else None)
    direction = -1.0 if (stats["corr"] or 0) < 0 else 1.0
    known = [v for v in per_fold if v is not None]
    out = {k: stats[k] for k in ("corr", "t_stat", "p_value", "effective_dates", "dates", "observations")}
    out.update({"folds": per_fold, "folds_known": len(known), "folds_agreeing": sum(1 for v in known if direction * v > 0)})
    return out, forecasts


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "tab"
    dataset, dates, symbols, x = load()
    beta = x[:, :, FEATURES.index("beta_252")]
    folds = list(zip(FOLD_STARTS[:-1], FOLD_STARTS[1:]))
    index = {d: i for i, d in enumerate(dates)}
    date_pos = np.array([dataset._index[d] for d in dates])
    results = {}
    seq = lstm_inputs(dataset, dates, symbols) if which == "lstm" else None
    for h in (HORIZONS if which == "tab" else LSTM_HORIZONS):
        y = targets(dataset, dates, symbols, h)
        names = ["ridge", "xgb_d2", "xgb_d3"] if which == "tab" else ["lstm"]
        oof = {m: np.full(y.shape, np.nan) for m in names}
        for a, b in folds:
            first_test = next((d for d in dataset.sessions if d >= a), None)
            if first_test is None:
                continue
            cut = dataset._index[first_test]
            train = [i for i in range(len(dates)) if date_pos[i] + h <= cut - 1]
            test = [i for i in range(len(dates)) if a <= dates[i] < b]
            if len(train) < 40 or not test:
                continue
            if which == "tab":
                xt, yt = x[train].reshape(-1, x.shape[2]), y[train].reshape(-1)
                ok = np.isfinite(xt).all(axis=1) & np.isfinite(yt)
                xq = x[test].reshape(-1, x.shape[2])
                okq = np.isfinite(xq).all(axis=1)
                for m, fit in (("ridge", lambda: fit_ridge(xt[ok], yt[ok])), ("xgb_d2", lambda: fit_xgb(xt[ok], yt[ok], 2)),
                               ("xgb_d3", lambda: fit_xgb(xt[ok], yt[ok], 3))):
                    pred = np.full(len(xq), np.nan)
                    pred[okq] = fit()(xq[okq])
                    oof[m][test] = pred.reshape(len(test), -1)
            else:
                st, yt = seq[train].reshape(-1, SEQ, 3), y[train].reshape(-1)
                ok = np.isfinite(st).all(axis=(1, 2)) & np.isfinite(yt)
                sq = seq[test].reshape(-1, SEQ, 3)
                okq = np.isfinite(sq).all(axis=(1, 2))
                acc = np.zeros(int(okq.sum()))
                started = time.time()
                for seed in (0, 1, 2):
                    predict, _ = fit_lstm(st[ok], yt[ok].astype(np.float32), seed)
                    acc += predict(sq[okq])
                pred = np.full(len(sq), np.nan)
                pred[okq] = acc / 3.0
                oof["lstm"][test] = pred.reshape(len(test), -1)
                print("h=%d fold %s: %d train sequences, %.0fs" % (h, a, int(ok.sum()), time.time() - started), flush=True)
        for m in names:
            np.save("fc/oof_%s_h%d.npy" % (m, h), oof[m])
            stats, forecasts = score(dataset, dates, symbols, neutral_z(oof[m], beta), h, folds)
            results["%s_h%d" % (m, h)] = stats
            print("%-8s h=%-2d corr %+.4f p %.3f eff %3.0f folds %s agree %d/%d" % (
                m, h, stats["corr"], stats["p_value"], stats["effective_dates"],
                " ".join("  n/a " if v is None else "%+.3f" % v for v in stats["folds"]), stats["folds_agreeing"],
                stats["folds_known"]), flush=True)
    json.dump(results, open("ml_results_%s.json" % which, "w"), indent=1)


if __name__ == "__main__":
    main()
