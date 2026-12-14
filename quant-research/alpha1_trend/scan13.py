"""Round 13 scan, tuning period only: the six variants of model.py at 21 sessions (or the horizon
given as the first argument).

Each variant is run once through the harness on data that ends at trained_through and scored
with the harness's functions on the common forecast dates (2022-12-06 onwards) and, for the
shorter lookbacks, on every date they have. Adds the chance figure with the backend's limit on
independent dates, and splits the pooled covariance into its cross-sectional part (which stocks)
and its level part (the average forecast over time against the average return)."""
import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.environ["LEAP4_QUANT_SCRIPTS"])
import alpha_harness as harness  # noqa: E402
import backtest  # noqa: E402
import optimize  # noqa: E402

TRAINED_THROUGH = "2024-12-31"
HORIZON = int(sys.argv[1]) if len(sys.argv) > 1 else 21  # 42 and 63: the extension of 13.4
COMMON_START = "2022-12-06"
VARIANTS = [{"lookback": lookback, "kind": kind} for lookback in (63, 126, 252) for kind in ("sign", "strength")]


def score(dataset, forecasts, start, blocks=4):
    sessions = [s for s in dataset.matured(dataset.forecast_sessions(start=start), HORIZON) if forecasts.get(s)]
    pairs = harness.collect_pairs(dataset, forecasts, sessions, HORIZON)
    stats = harness.score_pairs(pairs, HORIZON, dataset._index)
    per_block = []
    for part in optimize.blocks_of(sessions, blocks):
        wanted = set(part)
        per_block.append(harness.score_pairs([p for p in pairs if p[0] in wanted])["corr"])
    direction = -1.0 if (stats["corr"] or 0) < 0 else 1.0
    cap = (stats["dates"] + HORIZON - 1) / float(HORIZON)
    eff = min(stats["effective_dates"], cap)
    t_cap = stats["t_stat"] * math.sqrt(eff / stats["effective_dates"])
    p_cap = min(1.0, 2.0 * harness._student_tail(abs(t_cap), max(1.0, eff - 1.0)))
    # pooled covariance = cross-sectional part + level part
    x = np.array([p[2] for p in pairs])
    y = np.array([p[3] for p in pairs])
    by_date = {}
    for k, p in enumerate(pairs):
        by_date.setdefault(p[0], []).append(k)
    cross = level = 0.0
    for rows in by_date.values():
        xm, ym = x[rows].mean(), y[rows].mean()
        cross += float(((x[rows] - xm) * (y[rows] - ym)).sum())
        level += len(rows) * (xm - x.mean()) * (ym - y.mean())
    denom = len(x) * x.std() * y.std()
    out = {k: stats[k] for k in ("corr", "t_stat", "p_value", "effective_dates", "dates", "observations", "ic_mean",
                                 "rank_ic_mean", "first_session", "last_session")}
    out.update({"blocks": per_block, "blocks_agreeing": sum(1 for v in per_block if v is not None and direction * v > 0),
                "t_capped": t_cap, "p_capped": p_cap, "effective_capped": eff,
                "corr_cross_sectional_part": cross / denom, "corr_level_part": level / denom})
    return out


def main():
    dataset = backtest.tuning_view(backtest.load_dataset("data.json"), TRAINED_THROUGH)
    script = backtest.read_text("model.py")
    problems = harness.check_script(script)
    if problems:
        raise SystemExit("\n".join(problems))
    sessions = dataset.forecast_sessions()

    def one(params):
        run = harness.run_model(script, params, dataset, sessions, lookback=253, context=[], horizon=HORIZON,
                                limits=backtest.limits_for(dataset, len(sessions), HORIZON))
        return {"params": params, "errors": len(run.errors), "common": score(dataset, run.forecasts, COMMON_START),
                "all_dates": score(dataset, run.forecasts, None)}

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(one, VARIANTS))
    json.dump(results, open("scan13_results.json" if HORIZON == 21 else "scan13_results_h%d.json" % HORIZON, "w"), indent=1)
    for label in ("common", "all_dates"):
        print("== %s" % ("forecast dates from %s (the basis of the choice)" % COMMON_START if label == "common"
                         else "every date the lookback has data for (robustness)"))
        for r in results:
            x = r[label]
            print("L=%-3d %-8s corr %+.4f | capped t %5.2f p %.3f eff %4.1f (harness t %5.2f p %.3f) | blocks %s agree %d/4 | "
                  "which stocks %+.4f, level over time %+.4f | %s..%s (%d), errors %d" % (
                      r["params"]["lookback"], r["params"]["kind"], x["corr"], x["t_capped"], x["p_capped"], x["effective_capped"],
                      x["t_stat"], x["p_value"], " ".join("%+.3f" % b for b in x["blocks"]), x["blocks_agreeing"],
                      x["corr_cross_sectional_part"], x["corr_level_part"], x["first_session"], x["last_session"], x["dates"],
                      r["errors"]))


if __name__ == "__main__":
    main()
