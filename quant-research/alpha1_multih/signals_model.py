"""Round 11 scan model: one of 24 signals from rounds 1-10, chosen by params["signal"].

Every signal is computed from the daily bars up to the forecast date, made beta-neutral across
the basket (except beta and IVOL), standardised and clipped at +/-3. The forecast is
intercept + slope * 0.01 * z. Definitions: hypothesis.md.
"""

import numpy as np
import pandas as pd

BETA_WINDOW = 252
SCALE = 0.01


def _zscore(values):
    values = values.replace([np.inf, -np.inf], np.nan).dropna()
    if len(values) < 10:
        return values.iloc[0:0]
    spread = float(values.std(ddof=0))
    if not spread > 1e-12:
        return values.iloc[0:0]
    return ((values - values.mean()) / spread).clip(-3.0, 3.0)


def _neutral(values, beta, rescale=True):
    """Residual of a cross-sectional regression on a constant and beta."""
    values = values.replace([np.inf, -np.inf], np.nan).dropna()
    names = [s for s in values.index if s in beta.index]
    if len(names) < 10:
        return values.iloc[0:0]
    y = values[names].to_numpy(dtype=float)
    x = np.column_stack([np.ones(len(names)), beta[names].to_numpy(dtype=float)])
    coef = np.linalg.lstsq(x, y, rcond=None)[0]
    resid = pd.Series(y - x @ coef, index=names)
    if not rescale:
        return resid
    spread = float(resid.std(ddof=0))
    if not spread > 1e-12:
        return resid.iloc[0:0]
    return (resid / spread).clip(-3.0, 3.0)


def _market_model(returns, market):
    """Beta, IVOL and market-adjusted daily returns over the last BETA_WINDOW returns."""
    r = returns.iloc[-BETA_WINDOW:]
    m = market.iloc[-BETA_WINDOW:]
    r = r.loc[:, r.notna().all(axis=0)]
    if len(r) < BETA_WINDOW or r.shape[1] < 10 or m.isna().any():
        return None
    md = (m - m.mean()).to_numpy()
    rd = (r - r.mean()).to_numpy()
    beta = (rd.T @ md) / float(md @ md)
    resid = rd - np.outer(md, beta)
    names = r.columns
    adjusted = pd.DataFrame(r.to_numpy() - np.outer(m.to_numpy(), beta), index=r.index, columns=names)
    return pd.Series(beta, index=names), pd.Series(np.std(resid, axis=0), index=names), adjusted


def _ret(closes, n):
    return closes.iloc[-1] / closes.iloc[-1 - n] - 1.0


def _ma_ratio(relative, fast, slow):
    if len(relative) < slow:
        return pd.Series(dtype=float)
    return np.log(relative.iloc[-fast:].mean(skipna=False) / relative.iloc[-slow:].mean(skipna=False))


def _abnormal_volume(volumes, recent, base):
    """ln(mean volume of the `recent` sessions before as_of / mean of the `base` sessions before those)."""
    if len(volumes) < recent + base + 1:
        return pd.Series(dtype=float)
    new = volumes.iloc[-1 - recent:-1].mean(skipna=False)
    old = volumes.iloc[-1 - recent - base:-1 - recent].mean(skipna=False)
    return np.log(new / old)


def _peers(returns, closes, n, count=10):
    r = returns.iloc[-BETA_WINDOW:]
    r = r.loc[:, r.notna().all(axis=0)]
    if len(r) < BETA_WINDOW or r.shape[1] < count + 2:
        return pd.Series(dtype=float)
    corr = np.corrcoef(r.to_numpy().T)
    np.fill_diagonal(corr, -np.inf)
    nearest = np.argsort(-corr, axis=1)[:, :count]
    past = _ret(closes[r.columns], n).to_numpy()
    return pd.Series(np.mean(past[nearest], axis=1), index=r.columns)


def _pca_residual(returns, components=5, last=10):
    r = returns.iloc[-BETA_WINDOW:]
    r = r.loc[:, r.notna().all(axis=0)]
    if len(r) < BETA_WINDOW or r.shape[1] < components + 5:
        return pd.Series(dtype=float)
    z = r.to_numpy()
    z = (z - np.mean(z, axis=0)) / np.std(z, axis=0)
    u, s, vt = np.linalg.svd(z, full_matrices=False)
    resid = z - (u[:, :components] * s[:components]) @ vt[:components]
    return pd.Series(np.sum(resid[-last:], axis=0), index=r.columns)


def _factor_momentum(returns, context, formation=63):
    needed = ["SPY", "IWM", "IWD", "IWF", "MTUM", "USMV"]
    if any(s not in context.columns for s in needed):
        return pd.Series(dtype=float)
    r = returns.iloc[-BETA_WINDOW:]
    c = context[needed].iloc[-BETA_WINDOW:]
    r = r.loc[:, r.notna().all(axis=0)]
    if len(r) < BETA_WINDOW or c.isna().any().any() or r.shape[1] < 10:
        return pd.Series(dtype=float)
    factors = np.column_stack([c["IWM"] - c["SPY"], c["IWD"] - c["IWF"], c["MTUM"] - c["SPY"], c["USMV"] - c["SPY"]])
    x = np.column_stack([np.ones(len(c)), c["SPY"].to_numpy(), factors])
    coef = np.linalg.lstsq(x, r.to_numpy(), rcond=None)[0]  # (6, N)
    recent = np.sum(factors[-formation:], axis=0)
    return pd.Series(coef[2:].T @ recent, index=r.columns)


def _earnings_flag(volumes, as_of, horizon, slack=3, season_days=60, base=20, year=252):
    """1 where last year's announcement day plus `year` sessions falls in t-slack+1 .. t+horizon+slack,
    during the `season_days` calendar days after a calendar quarter end; 0 otherwise."""
    quarter_start = pd.Timestamp(year=as_of.year, month=3 * ((as_of.month - 1) // 3) + 1, day=1)
    n = len(volumes)
    low, high = year - horizon - slack, year + slack - 1  # sessions back from as_of
    if n <= high + base:
        return pd.Series(dtype=float)
    flag = pd.Series(0.0, index=volumes.columns)
    if (as_of - quarter_start).days + 1 > season_days:
        return flag
    v = volumes.where(volumes > 0)
    relative = v / v.rolling(base, min_periods=15).mean().shift(1)
    relative = relative.div(relative.median(axis=1), axis=0)
    quarters = np.asarray(relative.index.year * 4 + (relative.index.month - 1) // 3)
    ages = (n - 1) - np.arange(n)
    for quarter in np.unique(quarters[(ages >= low) & (ages <= high)]):
        rows = np.flatnonzero(quarters == quarter)
        block = relative.iloc[rows]
        enough = (block.notna().sum(axis=0) >= 55).to_numpy()  # the whole quarter must be in view
        if rows[-1] == n - 1 or not np.any(enough):
            continue
        values = block.to_numpy()[:, enough]
        peak = np.argmax(np.where(np.isnan(values), -np.inf, values), axis=0)
        age = ages[rows[peak]]
        hit = (age >= low) & (age <= high)
        flag[block.columns[enough][hit]] = 1.0
    return flag


def _raw_signal(name, data, closes, returns, adjusted, beta, ivol):
    basket = list(closes.columns)
    if name == "beta_252":
        return beta
    if name == "ivol_252":
        return ivol
    if name == "rev_5d":
        return _ret(closes, 5)
    if name == "rev_21d":
        return _ret(closes, 21)
    if name == "mom_12_1":
        return closes.iloc[-22] / closes.iloc[-253] - 1.0
    if name == "resmom_12_1":
        part = adjusted.iloc[:-21]
        return part.sum(axis=0) / (part.std(axis=0, ddof=0) * np.sqrt(len(part)))
    if name == "high52w":
        return closes.iloc[-1] / closes.iloc[-252:].max(skipna=False)
    if name in ("mad_21_200", "ma_5_21", "ma_21_63", "ma_63_200"):
        fast, slow = {"mad_21_200": (21, 200), "ma_5_21": (5, 21), "ma_21_63": (21, 63), "ma_63_200": (63, 200)}[name]
        relative = closes.div(data.closes["SPY"], axis=0)
        return _ma_ratio(relative, fast, slow)
    if name == "rvol_21":
        return returns.iloc[-21:].std(axis=0, ddof=0, skipna=False)
    if name == "rvol_21_126":
        return returns.iloc[-21:].std(axis=0, ddof=0, skipna=False) / returns.iloc[-126:].std(axis=0, ddof=0, skipna=False)
    if name == "abvol_5_63":
        return _abnormal_volume(data.volumes[basket], 5, 63)
    if name == "pcares_252_5_10":
        return _pca_residual(returns)
    if name == "facmom_252_63":
        return _factor_momentum(returns, data.closes[data.context].pct_change())
    if name == "overnight_21":
        gap = np.log(data.opens[basket] / closes.shift(1))
        return gap.iloc[-21:].sum(axis=0, skipna=False)
    if name == "max_21":
        return returns.iloc[-21:].max(axis=0, skipna=False)
    if name == "peer_r21":
        return _peers(returns, closes, 21)
    if name == "peer_r5":
        return _peers(returns, closes, 5)
    if name == "volmom_21":
        return _zscore(_ret(closes, 21)) * _zscore(_abnormal_volume(data.volumes[basket], 21, 126))
    if name == "volmom_5":
        return _zscore(_ret(closes, 5)) * _zscore(_abnormal_volume(data.volumes[basket], 5, 63))
    if name == "comp8":
        parts = [(+1, "mom_12_1"), (+1, "resmom_12_1"), (+1, "high52w"), (+1, "abvol_5_63"),
                 (-1, "rev_5d"), (-1, "rev_21d"), (-1, "overnight_21"), (-1, "max_21")]
        scores = [sign * _zscore(_raw_signal(part, data, closes, returns, adjusted, beta, ivol)) for sign, part in parts]
        return pd.concat(scores, axis=1).mean(axis=1, skipna=True)
    raise ValueError("unknown signal %r" % name)


def predict(data, params):
    name = str(params.get("signal"))
    slope = float(params.get("slope", 1.0))
    intercept = float(params.get("intercept", 0.0))
    basket = [s for s in data.basket if s in data.closes.columns]
    closes = data.closes[basket]
    if len(closes) < BETA_WINDOW + 1 or "SPY" not in data.closes.columns:
        return {}
    returns = closes.pct_change()
    market = data.closes["SPY"].pct_change()
    model = _market_model(returns, market)
    if model is None:
        return {}
    beta, ivol, adjusted = model
    if name in ("beta_252", "ivol_252"):
        z = _zscore(_raw_signal(name, data, closes, returns, adjusted, beta, ivol))
    elif name == "eap_annual":
        flag = _earnings_flag(data.volumes[basket], data.as_of, int(data.horizon))
        if flag.empty:
            return {}
        z = _neutral(flag, beta, rescale=False)
    else:
        z = _neutral(_raw_signal(name, data, closes, returns, adjusted, beta, ivol), beta)
    return {symbol: intercept + slope * SCALE * float(value) for symbol, value in z.items()}
