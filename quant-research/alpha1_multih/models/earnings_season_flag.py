"""Expected earnings announcement. A stock is flagged when the announcement it made a year ago (the day of its
calendar quarter with the largest volume relative to its own previous 20 sessions and to the basket's median that
day) plus 252 sessions falls between 2 sessions ago and horizon + 3 sessions ahead, and the date is within 60
calendar days after a calendar quarter end. The 0/1 flag is made beta-neutral across the basket (residual on a
constant and the 252-session beta to SPY). Forecast = intercept + slope * 0.01 * residual. Context: SPY.
Lookback 345."""

import numpy as np
import pandas as pd

SCALE = 0.01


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


def _market_model(returns, market, window):
    """Beta, IVOL and market-adjusted daily returns over the last `window` returns."""
    r = returns.iloc[-window:]
    m = market.iloc[-window:]
    r = r.loc[:, r.notna().all(axis=0)]
    if len(r) < window or r.shape[1] < 10 or m.isna().any():
        return None
    md = (m - m.mean()).to_numpy()
    rd = (r - r.mean()).to_numpy()
    beta = (rd.T @ md) / float(md @ md)
    resid = rd - np.outer(md, beta)
    names = r.columns
    adjusted = pd.DataFrame(r.to_numpy() - np.outer(m.to_numpy(), beta), index=r.index, columns=names)
    return pd.Series(beta, index=names), pd.Series(np.std(resid, axis=0), index=names), adjusted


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


def predict(data, params):
    window = int(params.get("window", 252))
    slope = float(params.get("slope", 1.0))
    intercept = float(params.get("intercept", 0.0))
    basket = [s for s in data.basket if s in data.closes.columns]
    closes = data.closes[basket]
    if len(closes) < window + 1 or "SPY" not in data.closes.columns:
        return {}
    returns = closes.pct_change()
    model = _market_model(returns, data.closes["SPY"].pct_change(), window)
    if model is None:
        return {}
    beta, ivol, adjusted = model
    flag = _earnings_flag(data.volumes[basket], data.as_of, int(data.horizon))
    if flag.empty:
        return {}
    z = _neutral(flag, beta, rescale=False)
    return {symbol: intercept + slope * SCALE * float(value) for symbol, value in z.items()}
