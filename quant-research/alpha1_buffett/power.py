"""Could the backend's test detect the Buffett Indicator even if it were right? Tuning data only.

The indicator is market value over GDP. Over a few years GDP is close to a smooth trend, so its
day-to-day movement is the market's: ln(ratio) = ln(market) - ln(GDP), with ln(GDP) growing at
about g a year. Its forecast is the market's return over the next ten years: if the ratio returns
to its trend over N years, the expected yearly return falls by (deviation) / N. Over h sessions
the forecast moves by (h / 252) x d(ln ratio) / N.

If that forecast were exactly right, the most its correlation with the realised h-session return
could be is sd(forecast) / sd(realised). The backend's p-value then depends on that correlation and
on the number of independent h-session periods in the holdout. Everything here uses SPY up to
2024-12-31 and two assumptions stated below; no 2025-26 price is read.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.environ["LEAP4_QUANT_SCRIPTS"])
import backtest  # noqa: E402

G = 0.05  # assumed nominal GDP growth a year (assumption; the order of US nominal growth)
REVERT_YEARS = 10  # assumed: the ratio returns to its trend over ten years (the indicator's own horizon)
HOLDOUT_SESSIONS = 483  # forecast dates in the 2025-26 holdout of a 5-session model (rounds 11, 14)

dataset = backtest.tuning_view(backtest.load_dataset("../alpha1_trend/data.json"), "2024-12-31")
spy = dataset.closes[:, dataset._column["SPY"]]
years = np.arange(len(spy)) / 252.0
log_ratio = np.log(spy) - G * years  # ln(market / GDP) up to a constant, GDP on its trend
print("SPY, %s .. %s: ln(market / GDP-trend) moved over a range of %.2f (sd %.3f)" % (
    dataset.sessions[0], dataset.sessions[-1], np.ptp(log_ratio), np.std(log_ratio)))
rng = np.random.default_rng(0)
print("\n%-8s %-22s %-20s %-22s %-14s %-12s %s" % ("horizon", "sd forecast (ideal)", "sd realised return", "best possible corr",
                                                   "holdout periods", "expected t", "chance of p <= 0.10 if exactly right"))
for h in (21, 42, 63):
    forecast = -(h / 252.0) * (log_ratio - log_ratio.mean()) / REVERT_YEARS
    realised = spy[h:] / spy[:-h] - 1.0
    rho = np.std(forecast[:-h]) / np.std(realised)
    periods = HOLDOUT_SESSIONS / h
    ncp = rho * math.sqrt(periods) / math.sqrt(1 - rho * rho)
    df = max(1.0, periods - 1.0)
    z = rng.standard_normal((200000,))
    chi = np.sqrt(rng.chisquare(df, size=200000) / df)
    t = (z + ncp) / chi
    crit = np.quantile(rng.standard_normal(200000) / np.sqrt(rng.chisquare(df, size=200000) / df), [0.05, 0.95])
    power = float(np.mean((t < crit[0]) | (t > crit[1])))
    print("%-8d %-22s %-20s %-22.3f %-14.0f %-12.2f %.0f%%  (a model with no skill: 10%%)" % (
        h, "%.2f%%" % (100 * np.std(forecast[:-h])), "%.1f%%" % (100 * np.std(realised)), rho, periods, ncp, 100 * power))
