"""A second chance figure for the tuning scan, to cross-check the harness's.

The harness sums the per-date products of standardised forecast and return and lets dates fewer
than `horizon` sessions apart covary with equal weight (Hansen-Hodrick). That sum can come out
below the plain variance, or negative, in which case the harness falls back to treating every
date as independent. This file recomputes the variance with Bartlett weights (Newey-West, lag
horizon - 1), which cannot go negative, and with non-overlapping dates. Tuning data only.
"""
import json
import math
import sys

import numpy as np

import scan

harness = scan.harness


def by_date_products(dataset, forecasts, horizon):
    sessions = [s for s in dataset.matured(dataset.forecast_sessions(), horizon) if forecasts.get(s)]
    pairs = harness.collect_pairs(dataset, forecasts, sessions, horizon)
    x = np.array([p[2] for p in pairs]); y = np.array([p[3] for p in pairs])
    prod = ((x - x.mean()) / x.std()) * ((y - y.mean()) / y.std())
    dates = sorted({p[0] for p in pairs})
    row = {d: i for i, d in enumerate(dates)}
    out = np.zeros(len(dates))
    for k, p in enumerate(pairs):
        out[row[p[0]]] += prod[k]
    return dates, out, len(pairs)


def chance(by_date, horizon):
    n = len(by_date)
    c = by_date - by_date.mean()
    plain = float(c @ c)
    hh, nw = plain, plain
    for k in range(1, min(horizon, n)):
        g = float(c[:-k] @ c[k:])
        hh += 2.0 * g
        nw += 2.0 * (1.0 - k / horizon) * g
    floored = hh < plain
    out = {"plain": plain, "hh_over_plain": hh / plain, "nw_over_plain": nw / plain, "hh_floored": floored}
    for name, var in (("harness", max(hh, plain)), ("bartlett", max(nw, plain))):
        eff = n * plain / var
        t = float(by_date.sum() / math.sqrt(var * n / (n - 1.0)))
        out[name] = {"t": t, "p": min(1.0, 2.0 * harness._student_tail(abs(t), max(1.0, eff - 1.0))), "eff": eff}
    # non-overlapping dates: one t per offset, averaged (each uses every horizon-th date)
    ts = []
    for off in range(horizon):
        sub = by_date[off::horizon]
        if len(sub) > 3 and sub.std(ddof=1) > 0:
            ts.append(sub.mean() / (sub.std(ddof=1) / math.sqrt(len(sub))))
    m = len(by_date[0::horizon])
    tbar = float(np.mean(ts))
    out["nonoverlap"] = {"t_mean": tbar, "dates": m, "p": min(1.0, 2.0 * harness._student_tail(abs(tbar), max(1.0, m - 1.0)))}
    return out


if __name__ == "__main__":
    dataset = scan.backtest.tuning_view(scan.backtest.load_dataset("data.json"), scan.TRAINED_THROUGH)
    res = json.load(open("scan_results.json"))
    out = {}
    for sig in scan.SIGNALS:
        out[sig] = {}
        for h in scan.HORIZONS:
            path = "fc/%s_h%d.json" % (sig, h) if sig == "eap_annual" else "fc/%s.json" % sig
            dates, prod, n = by_date_products(dataset, json.load(open(path)), h)
            c = chance(prod, h)
            assert abs(c["harness"]["t"] - res[sig]["by_horizon"][str(h)]["t_stat"]) < 1e-6, (sig, h)
            out[sig][h] = c
    json.dump(out, open("scan_robust.json", "w"), indent=1)
    print("%-16s %2s %8s %8s %6s | %8s %8s %6s | %8s %8s | %s" % ("signal", "h", "t_harn", "p_harn", "eff", "t_bart", "p_bart", "eff", "t_nonov", "p_nonov", "HH/plain"))
    for sig in ["beta_252", "ivol_252", "eap_annual", "peer_r21", "peer_r5", "comp8", "resmom_12_1", "mom_12_1"]:
        for h in scan.HORIZONS:
            c = out[sig][h]
            print("%-16s %2d %8.2f %8.4f %6.0f | %8.2f %8.4f %6.0f | %8.2f %8.4f | %6.2f%s" % (
                sig, h, c["harness"]["t"], c["harness"]["p"], c["harness"]["eff"], c["bartlett"]["t"], c["bartlett"]["p"],
                c["bartlett"]["eff"], c["nonoverlap"]["t_mean"], c["nonoverlap"]["p"], c["hh_over_plain"], " FLOORED" if c["hh_floored"] else ""))
