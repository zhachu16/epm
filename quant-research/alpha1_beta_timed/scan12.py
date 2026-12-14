"""Round 12 scan, tuning period only: beta_timed.py with each term, run once through the harness
on data that ends at trained_through, scored at 21, 42 and 63 sessions with the harness's
scoring; the chance figure is also given with the backend's limit on independent dates."""
import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "alpha1_multih"))
import scan  # noqa: E402

harness, backtest, optimize = scan.harness, scan.backtest, scan.optimize
DATA = os.path.join(HERE, "..", "alpha1_multih", "data.json")
OVERLAYS = ["none", "inv_var", "trend", "vrp", "trend_inv_var"]
HORIZONS = [21, 42, 63]
CONTEXT = ["SPY", "^VIX"]


def score(dataset, forecasts, horizon, blocks=4, start=None):
    """Harness statistics, plus t and p with effective dates limited to (dates + h - 1) / h, as the
    backend reports them."""
    sessions = [s for s in dataset.matured(dataset.forecast_sessions(start=start), horizon) if forecasts.get(s)]
    pairs = harness.collect_pairs(dataset, forecasts, sessions, horizon)
    stats = harness.score_pairs(pairs, horizon, dataset._index)
    per_block = []
    for part in optimize.blocks_of(sessions, blocks):
        wanted = set(part)
        per_block.append(harness.score_pairs([p for p in pairs if p[0] in wanted])["corr"])
    direction = -1.0 if (stats["corr"] or 0) < 0 else 1.0
    cap = (stats["dates"] + horizon - 1) / float(horizon)
    eff = min(stats["effective_dates"], cap)
    t_cap = stats["t_stat"] * math.sqrt(eff / stats["effective_dates"])
    p_cap = min(1.0, 2.0 * harness._student_tail(abs(t_cap), max(1.0, eff - 1.0)))
    out = {k: stats[k] for k in ("corr", "t_stat", "p_value", "effective_dates", "dates", "observations", "ic_mean",
                                 "first_session", "last_session")}
    out.update({"blocks": per_block, "blocks_agreeing": sum(1 for v in per_block if v is not None and direction * v > 0),
                "t_capped": t_cap, "p_capped": p_cap, "effective_capped": eff})
    return out


def main():
    start = sys.argv[1] if len(sys.argv) > 1 else None  # a later first forecast date: robustness only
    dataset = backtest.tuning_view(backtest.load_dataset(DATA), scan.TRAINED_THROUGH)
    script = backtest.read_text(os.path.join(HERE, "beta_timed.py"))
    problems = harness.check_script(script)
    if problems:
        raise SystemExit("\n".join(problems))
    sessions = dataset.forecast_sessions()

    def one(overlay):
        run = harness.run_model(script, {"overlay": overlay}, dataset, sessions, lookback=253, context=CONTEXT,
                                horizon=21, limits=backtest.limits_for(dataset, len(sessions), 21))
        return overlay, {h: score(dataset, run.forecasts, h, start=start) for h in HORIZONS}, len(run.errors), \
            next(iter(run.errors.items()), None), sum(1 for v in run.forecasts.values() if v)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(one, OVERLAYS))
    out = {o: {"by_horizon": rows, "errors": e, "first_error": fe, "dates_with_forecasts": n} for o, rows, e, fe, n in results}
    name = "scan12_results.json" if start is None else "scan12_results_from_%s.json" % start
    json.dump(out, open(os.path.join(HERE, name), "w"), indent=1)
    for o, rows, e, fe, n in results:
        print("%-14s dates with forecasts %d, errors %d %s" % (o, n, e, fe or ""))
        for h in HORIZONS:
            x = rows[h]
            print("    h=%-2d corr %+.4f | harness t %5.2f p %.4f eff %5.1f | capped t %5.2f p %.4f eff %4.1f | blocks %s agree %d/4 | %s..%s (%d)" % (
                h, x["corr"], x["t_stat"], x["p_value"], x["effective_dates"], x["t_capped"], x["p_capped"], x["effective_capped"],
                " ".join("%+.3f" % b for b in x["blocks"]), x["blocks_agreeing"], x["first_session"], x["last_session"], x["dates"]))


if __name__ == "__main__":
    main()
