"""What beta_252d measures, on the tuning period only (data ends 2024-12-31).

For each forecast date: the sum over stocks of standardised forecast x standardised h-session
return (what the pooled correlation is the average of), set against SPY's return over the same
h sessions.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "alpha1_multih"))
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "alpha1_multih"))
import robust  # noqa: E402
import scan  # noqa: E402

dataset = scan.backtest.tuning_view(scan.backtest.load_dataset("data.json"), scan.TRAINED_THROUGH)
forecasts = json.load(open("fc/beta_252.json"))
spy = dataset.closes[:, dataset._column["SPY"]]
for h in (1, 21, 63):
    dates, prod, n = robust.by_date_products(dataset, forecasts, h)
    idx = np.array([dataset._index[d] for d in dates])
    market = spy[idx + h] / spy[idx] - 1.0
    c = np.corrcoef(prod, market)[0, 1]
    slope, intercept = np.polyfit(market, prod, 1)
    up = market > 0
    print("h=%-2d dates %d | corr(per-date evidence, SPY %d-session return) = %+.2f | share of dates with SPY up %.0f%%"
          " | mean evidence when SPY up %+.2f, down %+.2f | evidence at SPY return 0: %+.2f (mean %+.2f)"
          % (h, len(dates), h, c, 100 * up.mean(), prod[up].mean(), prod[~up].mean(), intercept, prod.mean()))


def market_t(start, horizon):
    """t-statistic of SPY's own mean h-session return over the forecast dates from `start`, with the
    same allowance for overlap as the model's chance figure (Hansen-Hodrick, effective dates
    limited to (dates + h - 1) / h). Tuning data only."""
    import math

    sessions = [s for s in dataset.matured(dataset.forecast_sessions(start=start), horizon)]
    idx = np.array([dataset._index[d] for d in sessions])
    r = spy[idx + horizon] / spy[idx] - 1.0
    n = len(r)
    c = r - r.mean()
    plain = float(c @ c)
    var = plain + sum(2.0 * float(c[:-k] @ c[k:]) for k in range(1, horizon))
    var = max(var, plain)
    eff = min(n * plain / var, (n + horizon - 1) / float(horizon))
    return float(r.sum() / math.sqrt(plain * n / eff * n / (n - 1.0))), eff, float(r.mean())


print()
for start, label in (("2022-06-07", "from 2022-06-07"), ("2022-12-06", "from 2022-12-06")):
    for h in (21, 42, 63):
        t, eff, mean = market_t(start, h)
        print("SPY's own mean %d-session return, forecast dates %s: %+.1f%%, t %.2f (about %.0f independent periods)"
              % (h, label, 100 * mean, t, eff))
