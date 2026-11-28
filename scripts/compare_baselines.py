"""Add paired comparisons against every implemented baseline without refitting on the test set."""

import json

import pandas as pd

from seismoai.config import ROOT
from seismoai.db import ModelVersion, session
from seismoai.evaluation import paired_block_interval

report_path = ROOT / "artifacts/reports/latest-training.json"
report = json.loads(report_path.read_text())
path = ROOT / "artifacts/models" / report["version"] / "test-predictions.parquet"
predictions = pd.read_parquet(path)
for name, result in report["test_results"].items():
    result["baseline_comparisons"] = {
        baseline: paired_block_interval(
            predictions.observed, predictions[baseline], predictions[name], predictions.issuance
        )
        for baseline in (
            "historical_frequency",
            "stationary_poisson",
            "smoothed_poisson",
            "recent_rate_mixture",
        )
    }
report_path.write_text(json.dumps(report, indent=2))
(ROOT / "artifacts/models" / report["version"] / "report.json").write_text(json.dumps(report, indent=2))
with session() as db:
    row = db.get(ModelVersion, report["version"])
    row.report = report
for name in ("random_forest", "gru", "lstm", "tcn", "validation_ensemble"):
    print(name, report["test_results"][name]["baseline_comparisons"]["recent_rate_mixture"])
