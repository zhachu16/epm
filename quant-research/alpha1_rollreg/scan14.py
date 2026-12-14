"""Round 14 scan, tuning period only: the 18 variants of model.py (horizon 5 or 21, training
window 63 / 126 / 252, ridge 0 / 1 / 10).

Each variant is run once through the harness on data that ends at trained_through and scored
with the harness's functions on the common forecast dates (from 2023-07-11, the first date the
longest setting has data) and on every date it has. The chance figure is also given with the
backend's limit on independent dates."""
import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.environ["LEAP4_QUANT_SCRIPTS"])
import alpha_harness as harness  # noqa: E402
import backtest  # noqa: E402
import optimize  # noqa: E402

DATA = os.path.join("..", "alpha1_trend", "data.json")
TRAINED_THROUGH = "2024-12-31"
COMMON_START = "2023-07-11"
LOOKBACK = 400
VARIANTS = [(h, w, lam) for h in (5, 21) for w in (63, 126, 252) for lam in (0.0, 1.0, 10.0)]


def score(dataset, forecasts, horizon, start, blocks=4):
    sessions = [s for s in dataset.matured(dataset.forecast_sessions(start=start), horizon) if forecasts.get(s)]
    pairs = harness.collect_pairs(dataset, forecasts, sessions, horizon)
    stats = harness.score_pairs(pairs, horizon, dataset._index)
    per_block = []
    for part in optimize.blocks_of(sessions, blocks):
        wanted = set(part)
        per_block.append(harness.score_pairs([p for p in pairs if p[0] in wanted])["corr"])
    direction = -1.0 if (stats["corr"] or 0) < 0 else 1.0
    eff = min(stats["effective_dates"], (stats["dates"] + horizon - 1) / float(horizon))
    t_cap = stats["t_stat"] * math.sqrt(eff / stats["effective_dates"])
    p_cap = min(1.0, 2.0 * harness._student_tail(abs(t_cap), max(1.0, eff - 1.0)))
    out = {k: stats[k] for k in ("corr", "t_stat", "p_value", "effective_dates", "dates", "observations", "ic_mean",
                                 "rank_ic_mean", "first_session", "last_session")}
    out.update({"blocks": per_block, "blocks_agreeing": sum(1 for v in per_block if v is not None and direction * v > 0),
                "t_capped": t_cap, "p_capped": p_cap, "effective_capped": eff})
    return out


def main():
    dataset = backtest.tuning_view(backtest.load_dataset(DATA), TRAINED_THROUGH)
    script = backtest.read_text("model.py")
    problems = harness.check_script(script)
    if problems:
        raise SystemExit("\n".join(problems))
    sessions = dataset.forecast_sessions(start="2022-08-01")

    def one(variant):
        horizon, window, ridge = variant
        params = {"train_window": window, "ridge": ridge}
        run = harness.run_model(script, params, dataset, sessions, lookback=LOOKBACK, context=[], horizon=horizon,
                                limits=backtest.limits_for(dataset, len(sessions), horizon))
        return {"horizon": horizon, "params": params, "errors": len(run.errors),
                "seconds_per_date": run.model_seconds / len(sessions),
                "common": score(dataset, run.forecasts, horizon, COMMON_START),
                "all_dates": score(dataset, run.forecasts, horizon, None)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(one, VARIANTS))
    json.dump(results, open("scan14_results.json", "w"), indent=1)
    for label in ("common", "all_dates"):
        print("== %s" % ("forecast dates from %s (the basis of the choice)" % COMMON_START if label == "common"
                         else "every date the setting has data for (robustness)"))
        for r in results:
            x = r[label]
            print("h=%-2d W=%-3d ridge=%-4s corr %+.4f | capped t %5.2f p %.3f eff %4.1f | harness t %5.2f p %.3f eff %5.1f | blocks %s "
                  "agree %d/4 | %s..%s (%d) errors %d %.3fs/date" % (
                      r["horizon"], r["params"]["train_window"], r["params"]["ridge"], x["corr"], x["t_capped"], x["p_capped"],
                      x["effective_capped"], x["t_stat"], x["p_value"], x["effective_dates"],
                      " ".join("%+.3f" % b for b in x["blocks"]), x["blocks_agreeing"], x["first_session"], x["last_session"],
                      x["dates"], r["errors"], r["seconds_per_date"]))


if __name__ == "__main__":
    main()
