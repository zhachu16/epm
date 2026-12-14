"""Market beta with a timing term (round 12 scan model; the submitted model is cut from this).

For each stock of the basket: OLS beta of its daily returns to SPY over the last `window`
sessions (as many as the data holds, at least `min_window`), standardised across the basket on
the date and clipped at +/-3. The tilt is multiplied by a term known at the forecast date,
params["overlay"]:

    none            1
    inv_var         (1% / s21)^2, s21 = std of SPY's last 21 daily returns
    trend           sign(SPY / mean of its last 200 closes - 1)
    vrp             ((VIX / 100)^2 / 252 - s21^2) / (1%)^2
    trend_inv_var   trend x inv_var

Forecast = intercept + slope * 0.01 * z * term. Context: SPY, ^VIX (vrp only).
"""

import numpy as np
import pandas as pd

SCALE = 0.01
REF = 0.01  # a daily standard deviation of 1%: only fixes the unit of the term


def _zscore(values):
    values = values.replace([np.inf, -np.inf], np.nan).dropna()
    if len(values) < 10:
        return values.iloc[0:0]
    spread = float(values.std(ddof=0))
    if not spread > 1e-12:
        return values.iloc[0:0]
    return ((values - values.mean()) / spread).clip(-3.0, 3.0)


def _beta(returns, market, window, min_window):
    n = min(window, len(returns) - 1)
    if n < min_window:
        return pd.Series(dtype=float)
    r = returns.iloc[-n:]
    m = market.iloc[-n:]
    r = r.loc[:, r.notna().all(axis=0)]
    if r.shape[1] < 10 or m.isna().any():
        return pd.Series(dtype=float)
    md = (m - m.mean()).to_numpy()
    rd = (r - r.mean()).to_numpy()
    return pd.Series((rd.T @ md) / float(md @ md), index=r.columns)


def _term(name, data, market):
    spy = data.closes["SPY"]
    recent = market.iloc[-21:]
    if recent.isna().any() or len(recent) < 21:
        return None
    variance = float(np.mean((recent - recent.mean()) ** 2))
    if name == "none":
        return 1.0
    if name == "inv_var":
        return REF * REF / variance if variance > 0 else None
    if name in ("trend", "trend_inv_var"):
        closes = spy.iloc[-200:]
        if len(closes) < 126 or closes.isna().any():
            return None
        trend = 1.0 if float(spy.iloc[-1]) > float(closes.mean()) else -1.0
        if name == "trend":
            return trend
        return trend * REF * REF / variance if variance > 0 else None
    if name == "vrp":
        if "^VIX" not in data.closes.columns:
            return None
        vix = float(data.closes["^VIX"].iloc[-1])
        if not vix > 0:
            return None
        return ((vix / 100.0) ** 2 / 252.0 - variance) / (REF * REF)
    raise ValueError("unknown overlay %r" % name)


def predict(data, params):
    window = int(params.get("window", 252))
    min_window = int(params.get("min_window", 126))
    overlay = str(params.get("overlay", "none"))
    slope = float(params.get("slope", 1.0))
    intercept = float(params.get("intercept", 0.0))
    basket = [s for s in data.basket if s in data.closes.columns]
    if "SPY" not in data.closes.columns:
        return {}
    market = data.closes["SPY"].pct_change()
    z = _zscore(_beta(data.closes[basket].pct_change(), market, window, min_window))
    if z.empty:
        return {}
    term = _term(overlay, data, market)
    if term is None or not np.isfinite(term):
        return {}
    return {symbol: intercept + slope * SCALE * term * float(value) for symbol, value in z.items()}
