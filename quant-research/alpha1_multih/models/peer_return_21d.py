"""Peer return, 21 sessions. For each stock: the mean 21-session return of the 10 basket names whose daily
returns correlate most with its own over 252 sessions; made beta-neutral across the basket (residual on a constant
and the 252-session beta to SPY), divided by its cross-sectional standard deviation, clipped at +/-3.
Forecast = intercept + slope * 0.01 * z. Context: SPY. Lookback 253."""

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


def _ret(closes, n):
    return closes.iloc[-1] / closes.iloc[-1 - n] - 1.0


def _peers(returns, closes, n, window, count=10):
    r = returns.iloc[-window:]
    r = r.loc[:, r.notna().all(axis=0)]
    if len(r) < window or r.shape[1] < count + 2:
        return pd.Series(dtype=float)
    corr = np.corrcoef(r.to_numpy().T)
    np.fill_diagonal(corr, -np.inf)
    nearest = np.argsort(-corr, axis=1)[:, :count]
    past = _ret(closes[r.columns], n).to_numpy()
    return pd.Series(np.mean(past[nearest], axis=1), index=r.columns)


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
    z = _neutral(_peers(returns, closes, 21, window), beta)
    return {symbol: intercept + slope * SCALE * float(value) for symbol, value in z.items()}
