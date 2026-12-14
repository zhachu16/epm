"""Feature panel for the fitted models: each raw signal's cross-sectional rank per date, produced
by features_model.py through the harness on data that ends at trained_through (or, with
--all, on the whole file: used only to build a model that is already final)."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import scan

FEATURES = ["rev_5d", "rev_21d", "mom_12_1", "resmom_12_1", "high52w", "mad_21_200", "ma_5_21", "ma_21_63",
            "ma_63_200", "rvol_21", "rvol_21_126", "abvol_5_63", "pcares_252_5_10", "ivol_252", "overnight_21",
            "max_21", "peer_r21", "peer_r5", "beta_252"]

if __name__ == "__main__":
    dataset = scan.backtest.tuning_view(scan.backtest.load_dataset("data.json"), scan.TRAINED_THROUGH)
    script = scan.backtest.read_text("features_model.py")
    assert not scan.harness.check_script(script)
    sessions = dataset.forecast_sessions()

    def one(name):
        r = scan.harness.run_model(script, {"signal": name}, dataset, sessions, lookback=253, context=scan.CONTEXT,
                                   horizon=1, limits=scan.backtest.limits_for(dataset, len(sessions), 1))
        assert not r.errors, (name, list(r.errors.items())[:2])
        return name, r.forecasts

    with ThreadPoolExecutor(max_workers=4) as pool:
        panel = dict(pool.map(one, FEATURES))
    json.dump(panel, open("fc/features_tuning.json", "w"))
    print({k: sum(1 for v in f.values() if v) for k, f in panel.items()})
