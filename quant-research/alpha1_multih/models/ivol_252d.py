"""Idiosyncratic volatility. For each stock of the basket: the standard deviation of the residual of a market
model (daily returns on SPY, 252 sessions), standardised across the basket on the date and clipped at +/-3.
Forecast = intercept + slope * 0.01 * z. Context: SPY. Lookback 253."""

import numpy as np
import pandas as pd

SCALE = 0.01


def _zscore(values):
    values = values.replace([np.inf, -np.inf], np.nan).dropna()
    if len(values) < 10:
        return values.iloc[0:0]
    spread = float(values.std(ddof=0))
    if not spread > 1e-12:
        return values.iloc[0:0]
    return ((values - values.mean()) / spread).clip(-3.0, 3.0)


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
    z = _zscore(ivol)
    return {symbol: intercept + slope * SCALE * float(value) for symbol, value in z.items()}
