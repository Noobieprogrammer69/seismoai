"""Reproduce saved reference inference/metrics without fitting or changing scientific artifacts."""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss
from threadpoolctl import threadpool_limits

from seismoai.config import ROOT, utcnow
from seismoai.durable import write_json
from seismoai.features import FEATURES


def main():
    directory = ROOT / "artifacts/research/v2-20261126T101650-9d6f32"
    report = json.loads((directory / "report.json").read_text())
    saved = pd.read_parquet(directory / "test-predictions.parquet")
    samples = pd.read_parquet(directory / "samples.parquet")
    bundle = joblib.load(directory / "candidates.joblib")
    aligned = saved[["issuance", "cell_id"]].merge(samples, on=["issuance", "cell_id"], validate="one_to_one")
    with threadpool_limits(2):
        raw = bundle["models"]["random_forest_reference"].predict_proba(aligned[FEATURES])[:, 1]
        inferred = bundle["calibrators"]["random_forest_reference"].predict(raw)
    assert np.allclose(inferred, saved.random_forest_reference, atol=1e-12, rtol=0)
    y = (saved.observed > 0).astype(int)
    metrics = {}
    for name, prior in report["test_results"].items():
        p = saved[name].to_numpy()
        assert np.isfinite(p).all() and ((p >= 0) & (p <= 1)).all()
        p = np.clip(p, 1e-7, 1 - 1e-7)  # Match the saved evaluation convention.
        actual = {"brier": float(brier_score_loss(y, p)), "log_loss": float(log_loss(y, p, labels=[0, 1]))}
        delta = {k: actual[k] - prior[k] for k in actual}
        # Saved neural float32 outputs reproduce to float32 precision after Parquet conversion.
        tolerance = 1e-8 if name == "gru" else 1e-12
        assert all(abs(d) < tolerance for d in delta.values()), (name, delta)
        metrics[name] = actual | {"difference_from_saved_report": delta, "tolerance": tolerance}
    splits = report["splits"]
    order = [splits[k] for k in ("training", "calibration", "selection", "test")]
    assert all(
        pd.Timestamp(a["label_available_by"]) < pd.Timestamp(b["first_issue"])
        for a, b in zip(order, order[1:])
    )
    result = {
        "verified_at": utcnow().isoformat() + "Z",
        "source_experiment": report["version"],
        "configuration": report["configuration"],
        "splits": splits,
        "test_samples": len(saved),
        "positive_samples": int(y.sum()),
        "calibrated_reference_inference_reproduced": True,
        "metrics": metrics,
        "retrained": False,
        "new_independent_evidence": False,
        "interpretation": "Previously inspected exploratory historical test; no new tuning, regional transfer or prospective skill claim.",
        "source_hashes": {
            name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
            for name in ("report.json", "test-predictions.parquet", "candidates.joblib", "samples.parquet")
        },
    }
    write_json(ROOT / "artifacts/reports/nextgen-reference-audit.json", result)
    print(
        json.dumps(
            {
                "reference_brier": metrics["random_forest_reference"]["brier"],
                "samples": len(saved),
                "inference_reproduced": True,
            }
        )
    )


if __name__ == "__main__":
    main()
