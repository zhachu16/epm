"""Round 11 horizon scan, tuning period only.

Runs each signal of signals_model.py once through the harness (the engine of backtest.py and
optimize.py, unmodified) on data that ends at trained_through, then scores the same forecasts
against the returns of every horizon with the harness's own scoring. eap_annual is run once per
horizon, because its forecast depends on the horizon. Nothing after trained_through is loaded.
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

# the leap4-quant-research skill's scripts folder (backtest.py, optimize.py, alpha_harness.py)
S = os.environ["LEAP4_QUANT_SCRIPTS"]
sys.path.insert(0, S)
import alpha_harness as harness  # noqa: E402
import backtest  # noqa: E402
import optimize  # noqa: E402

TRAINED_THROUGH = "2024-12-31"
HORIZONS = [1, 5, 10, 21, 42, 63]
CONTEXT = ["SPY", "QQQ", "IWM", "IWD", "IWF", "MTUM", "USMV", "^VIX"]
SIGNALS = ["rev_5d", "rev_21d", "mom_12_1", "resmom_12_1", "high52w", "mad_21_200", "ma_5_21", "ma_21_63",
           "ma_63_200", "rvol_21", "rvol_21_126", "abvol_5_63", "pcares_252_5_10", "beta_252", "ivol_252",
           "facmom_252_63", "eap_annual", "overnight_21", "max_21", "peer_r21", "peer_r5", "volmom_21", "volmom_5",
           "comp8"]


def stats_at(dataset, forecasts, horizon, blocks=4):
    sessions = [s for s in dataset.matured(dataset.forecast_sessions(), horizon) if forecasts.get(s)]
    pairs = harness.collect_pairs(dataset, forecasts, sessions, horizon)
    stats = harness.score_pairs(pairs, horizon, dataset._index)
    per_block = []
    for part in optimize.blocks_of(sessions, blocks):
        wanted = set(part)
        per_block.append(harness.score_pairs([p for p in pairs if p[0] in wanted])["corr"])
    direction = -1.0 if (stats["corr"] or 0) < 0 else 1.0
    agreeing = sum(1 for v in per_block if v is not None and direction * v > 0)
    keep = ("corr", "t_stat", "p_value", "effective_dates", "dates", "observations", "ic_mean", "ic_t", "rank_ic_mean",
            "first_session", "last_session", "declared_share")
    out = {k: stats[k] for k in keep}
    out.update({"blocks": per_block, "blocks_agreeing": agreeing})
    return out


def run(dataset, script, signal, horizon, lookback, sessions=None):
    sessions = sessions or dataset.forecast_sessions()
    result = harness.run_model(script, {"signal": signal}, dataset, sessions, lookback=lookback, context=CONTEXT,
                               horizon=horizon, limits=backtest.limits_for(dataset, len(sessions), horizon))
    return result


def main():
    only = sys.argv[1:] or SIGNALS
    dataset = backtest.tuning_view(backtest.load_dataset("data.json"), TRAINED_THROUGH)
    script = backtest.read_text("signals_model.py")
    problems = harness.check_script(script)
    if problems:
        raise SystemExit("\n".join(problems))

    def one(signal):
        rows = {}
        info = {}
        if signal == "eap_annual":
            for h in HORIZONS:
                r = run(dataset, script, signal, h, 345)
                json.dump(r.forecasts, open("fc/%s_h%d.json" % (signal, h), "w"))
                rows[h] = stats_at(dataset, r.forecasts, h)
                info[h] = {"errors": len(r.errors), "first_error": next(iter(r.errors.items()), None),
                           "seconds_per_date": r.model_seconds / max(1, len(dataset.forecast_sessions()))}
        else:
            r = run(dataset, script, signal, 1, 253)
            json.dump(r.forecasts, open("fc/%s.json" % signal, "w"))
            for h in HORIZONS:
                rows[h] = stats_at(dataset, r.forecasts, h)
            info = {"errors": len(r.errors), "first_error": next(iter(r.errors.items()), None),
                    "seconds_per_date": r.model_seconds / max(1, len(dataset.forecast_sessions()))}
        return signal, rows, info

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(one, only))
    out = {s: {"by_horizon": rows, "run": info} for s, rows, info in results}
    json.dump(out, open("scan_results.json" if not sys.argv[1:] else "scan_partial.json", "w"), indent=1)
    for s, rows, info in results:
        print(s, json.dumps(info, default=str)[:300])


if __name__ == "__main__":
    main()
