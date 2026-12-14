"""Time-series momentum (trend following) per stock.

For each stock of the basket, from its last `lookback` + 1 closes: the daily log returns, their
sum R and their standard deviation s. Trend strength T = R / (s * sqrt(lookback)), the t-statistic
of the stock's own trend. The forecast over data.horizon sessions is

    intercept + slope * s * sqrt(horizon) * g(T)

with g = sign(T) (kind "sign") or T clipped at +/-2 (kind "strength"). The forecast is not
centred across the basket: when most stocks are in an up-trend, most forecasts are positive.
No context symbols.
"""

import numpy as np


def predict(data, params):
    lookback = int(params.get("lookback", 252))
    kind = str(params.get("kind", "sign"))
    slope = float(params.get("slope", 1.0))
    intercept = float(params.get("intercept", 0.0))
    basket = [s for s in data.basket if s in data.closes.columns]
    closes = data.closes[basket]
    if len(closes) < lookback + 1:
        return {}
    window = closes.iloc[-(lookback + 1):]
    window = window.loc[:, window.notna().all(axis=0)]
    if window.shape[1] == 0:
        return {}
    daily = np.log(window).diff().iloc[1:]
    spread = daily.std(axis=0, ddof=0)
    strength = (daily.sum(axis=0) / (spread * np.sqrt(float(lookback)))).replace([np.inf, -np.inf], np.nan).dropna()
    if strength.empty:
        return {}
    shape = np.sign(strength) if kind == "sign" else strength.clip(-2.0, 2.0)
    forecast = intercept + slope * spread[strength.index] * np.sqrt(float(data.horizon)) * shape
    return {symbol: float(value) for symbol, value in forecast.items()}
