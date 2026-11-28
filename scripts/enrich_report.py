"""Compute extra diagnostics on the frozen test labels without changing selected models or scores."""

import json
import time

import pandas as pd
import torch

from seismoai.config import ROOT
from seismoai.db import ModelVersion, session
from seismoai.evaluation import metrics
from seismoai.features import split_samples
from seismoai.forecasting import predict
from seismoai.training import load_active

started = time.perf_counter()
bundle = load_active()
torch.set_num_threads(bundle["config"]["threads"])
samples = pd.read_parquet(ROOT / "data/features/samples.parquet")
*_, test = split_samples(samples)
probability, expected, members = predict(bundle, samples, return_members=True)
members["validation_ensemble"] = (probability, expected)
report_path = ROOT / "artifacts/reports/latest-training.json"
report = json.loads(report_path.read_text())
prediction_path = ROOT / "artifacts/models" / report["version"] / "test-predictions.parquet"
original = pd.read_parquet(prediction_path)
mask = samples.index.isin(test.index)
for name, (_, expected_count) in members.items():
    extra = metrics(original.observed, original[name], test["count"], expected_count[mask])
    for field in (
        "expected_calibration_error",
        "false_alarm_ratio",
        "count_interval_coverage_95_poisson_assumption",
    ):
        report["test_results"][name][field] = extra[field]
    original[name + "_expected_count"] = expected_count[mask]
original["observed_count"] = test["count"].to_numpy()
original.to_parquet(prediction_path, index=False)
report["posthoc_diagnostics_seconds"] = time.perf_counter() - started
report_path.write_text(json.dumps(report, indent=2))
(ROOT / "artifacts/models" / report["version"] / "report.json").write_text(json.dumps(report, indent=2))
with session() as db:
    db.get(ModelVersion, report["version"]).report = report
print(
    "Frozen-test count coverage, calibration error and false alarm ratio recorded; original Brier/log-loss and selection unchanged."
)
