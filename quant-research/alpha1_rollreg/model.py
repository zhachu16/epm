"""A cross-sectional regression refitted at every forecast date.

At the close of the forecast date, for each of the `train_window` most recent dates whose
`horizon`-session return has ended, 13 features per stock are computed from the daily bars,
standardised across the basket on their date and clipped at 3. The target is the stock's return
over the next `horizon` sessions minus the basket's mean. One pooled regression without
intercept gives the coefficients b = (X'X / n + ridge * I)^-1 X'y / n (ridge = 0: plain least
squares). The forecast is (features on the forecast date) . b, the expected return relative to
the basket, times `slope`.

Needs train_window + horizon + 126 sessions of data; a stock needs all of them. No context
symbols. Nothing is stored between dates: the fit is made again on every call.
"""

import numpy as np
import pandas as pd

LONGEST = 126  # sessions the slowest feature looks back over
PEERS = 10


def _rolling_sum(m, n):
    """Per column, the sum of the last n rows; NaN for the first n - 1 rows."""
    c = np.cumsum(m, axis=0)
    out = np.full(m.shape, np.nan)
    out[n - 1:] = c[n - 1:] - np.concatenate([np.zeros((1, m.shape[1])), c[:-n]], axis=0)
    return out


def _lagged(m, k):
    """Row i holds row i - k; NaN for the first k rows."""
    out = np.full(m.shape, np.nan)
    out[k:] = m[:-k]
    return out


def _standardise(m):
    """Each row minus its mean, over its standard deviation, clipped at 3."""
    mean = np.mean(m, axis=1, keepdims=True)
    spread = np.std(m, axis=1, keepdims=True)
    return np.clip((m - mean) / np.where(spread > 1e-12, spread, 1.0), -3.0, 3.0)


def _features(close, open_, high, low, volume):
    """13 features, each sessions x stocks; rows before LONGEST are not usable."""
    logc = np.log(close)
    daily = np.zeros(logc.shape)
    daily[1:] = logc[1:] - logc[:-1]
    gap = np.zeros(logc.shape)
    gap[1:] = np.log(open_[1:] / close[:-1])
    spread = high - low
    position = np.where(spread > 0, (close - low) / np.where(spread > 0, spread, 1.0), 0.5)

    def deviation(n):
        mean = _rolling_sum(daily, n) / n
        return np.sqrt(np.maximum(_rolling_sum(daily * daily, n) / n - mean * mean, 0.0))

    vol21, vol126 = deviation(21), deviation(LONGEST)
    market = np.mean(daily, axis=1, keepdims=True)
    mean_stock, mean_market = _rolling_sum(daily, LONGEST) / LONGEST, _rolling_sum(market, LONGEST) / LONGEST
    covariance = _rolling_sum(daily * market, LONGEST) / LONGEST - mean_stock * mean_market
    variance = _rolling_sum(market * market, LONGEST) / LONGEST - mean_market * mean_market
    ret21 = logc - _lagged(logc, 21)
    correlation = np.corrcoef(daily[-LONGEST:].T)
    np.fill_diagonal(correlation, -np.inf)
    nearest = np.argsort(-correlation, axis=1)[:, :PEERS]
    weights = np.zeros(correlation.shape)
    np.put_along_axis(weights, nearest, 1.0 / PEERS, axis=1)
    return [
        logc - _lagged(logc, 5),
        ret21,
        logc - _lagged(logc, 63),
        _lagged(logc, 21) - _lagged(logc, LONGEST),
        vol21,
        np.log(vol21 / vol126),
        pd.DataFrame(daily).rolling(21).max().to_numpy(),
        _rolling_sum(gap, 21),
        _rolling_sum(np.log(high / low), 21) / 21.0,
        _rolling_sum(position, 5) / 5.0,
        np.log(_lagged(_rolling_sum(volume, 5), 1) / 5.0) - np.log(_lagged(_rolling_sum(volume, 63), 6) / 63.0),
        covariance / variance,
        ret21 @ weights.T,
    ]


def predict(data, params):
    window = int(params.get("train_window", 126))
    ridge = float(params.get("ridge", 0.0))
    slope = float(params.get("slope", 1.0))
    intercept = float(params.get("intercept", 0.0))
    horizon = int(data.horizon)
    need = window + horizon + LONGEST
    basket = [s for s in data.basket if s in data.closes.columns]
    if len(data.closes) < need or len(basket) < 2 * PEERS:
        return {}
    frames = [data.closes[basket], data.opens[basket], data.highs[basket], data.lows[basket], data.volumes[basket]]
    arrays = [f.iloc[-need:].to_numpy(dtype=float) for f in frames]
    whole = np.ones(len(basket), dtype=bool)
    for a in arrays:
        whole &= np.all(np.isfinite(a) & (a > 0), axis=0)
    names = [s for s, keep in zip(basket, whole) if keep]
    if len(names) < 2 * PEERS:
        return {}
    close, open_, high, low, volume = [a[:, whole] for a in arrays]
    first = need - horizon - window  # = LONGEST: the earliest date with every feature
    rows = np.arange(first, need - horizon)
    x = np.stack([_standardise(f[first:]) for f in _features(close, open_, high, low, volume)], axis=2)
    if not np.all(np.isfinite(x)):
        return {}
    y = close[rows + horizon] / close[rows] - 1.0
    y = y - np.mean(y, axis=1, keepdims=True)
    limit = 3.0 * np.std(y, axis=1, keepdims=True)
    y = np.clip(y, -limit, limit)
    train = x[: len(rows)].reshape(-1, x.shape[2])
    n = float(len(train))
    gram = train.T @ train / n + max(ridge, 1e-9) * np.eye(x.shape[2])
    coefficients = np.linalg.solve(gram, train.T @ y.reshape(-1) / n)
    forecast = x[-1] @ coefficients
    return {symbol: intercept + slope * float(value) for symbol, value in zip(names, forecast)}
