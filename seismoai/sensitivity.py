"""Frozen-model sensitivity to retrospective reporting-delay assumptions."""

import json

import pandas as pd

from .config import ROOT
from .evaluation import metrics
from .features import catalog, snapshot, split_samples
from .forecasting import predict
from .training import load_active


def reporting_delay_sensitivity(delays=(0, 1, 3, 7)):
    bundle = load_active()
    config = bundle["config"]
    original = pd.read_parquet(ROOT / "data/features/samples.parquet")
    _, _, _, test = split_samples(original)
    dates = sorted(original.issuance.unique())
    first = dates.index(test.issuance.min().to_datetime64())
    selected_dates = dates[max(0, first - config["sequence_length"] + 1) :]
    frame = catalog()
    rows = []
    for delay in delays:
        alternative = config | {"reporting_delay_days": delay}
        samples = pd.concat([snapshot(frame, d, alternative) for d in selected_dates], ignore_index=True)
        probability, expected = predict(bundle, samples)
        mask = samples.issuance >= test.issuance.min()
        row = {
            "reporting_delay_days": delay,
            "metrics": metrics(
                samples.loc[mask, "target"], probability[mask], samples.loc[mask, "count"], expected[mask]
            ),
        }
        rows.append(row)
        print(f"delay={delay} days: Brier={row['metrics']['brier']:.5f}", flush=True)
    report = {
        "model_version": bundle["version"],
        "model": bundle["selected"],
        "method": "Frozen trained artifacts; identical final-test labels; input observations delayed by 0, 1, 3 or 7 days. Sequence context includes preceding windows.",
        "results": rows,
        "limitations": "This cannot reconstruct historical preferred solutions or original publication times. It is a timing sensitivity test, not a prospective result.",
    }
    (ROOT / "artifacts/reports/reporting-delay-sensitivity.json").write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    reporting_delay_sensitivity()
