"""Optional integration checks on actual acquired data and trained artifacts; no fabricated forecasts."""

import json

import numpy as np
import pandas as pd
import pytest

from seismoai.config import ROOT
from seismoai.db import digest_json
from seismoai.features import catalog, snapshot
from seismoai.forecasting import predict
from seismoai.training import load_active

pytestmark = pytest.mark.skipif(
    not (ROOT / "artifacts/models/active.json").exists(),
    reason="Requires make bootstrap with actual public data",
)


def test_real_catalog_source_and_quality():
    frame = catalog()
    assert len(frame) > 100
    assert frame.latitude.between(-90, 90).all()
    assert frame.longitude.between(-180, 180).all()
    assert not frame.id.str.startswith("synthetic").any()
    assert frame.id.is_unique
    assert frame.time.min().year >= 1900


def test_actual_artifacts_reload_and_generate_probabilities():
    bundle = load_active()
    frame = catalog()
    issue = frame.time.max() + pd.Timedelta(days=2)
    config = bundle["config"]
    history = pd.concat(
        [
            snapshot(frame, issue - pd.Timedelta(days=config["step_days"] * i), config, labels=False)
            for i in reversed(range(config["sequence_length"]))
        ],
        ignore_index=True,
    )
    probability, expected, members = predict(bundle, history, return_members=True)
    assert np.isfinite(probability).all() and np.all((probability >= 0) & (probability <= 1))
    assert np.isfinite(expected).all() and (expected >= 0).all()
    assert "stationary_poisson" in members
    assert len(bundle["_artifact_sha256"]) == 64


def test_frozen_initial_experiment_catalog_matches_source_hash():
    report = json.loads((ROOT / "artifacts/reports/latest-training.json").read_text())
    path = ROOT / "artifacts/models" / report["version"] / "catalog-snapshot.parquet"
    if not path.exists():
        pytest.skip("No preserved snapshot for this run")
    frame = pd.read_parquet(path)
    assert (
        digest_json(frame[["id", "raw_hash"]].values.tolist()) == report["feature_metadata"]["dataset_hash"]
    )


def test_public_anomaly_scoring_never_trains(monkeypatch):
    from sklearn.ensemble import IsolationForest

    from seismoai.analysis import anomalies

    monkeypatch.setattr(
        IsolationForest, "fit", lambda *args, **kwargs: pytest.fail("A public read must not train")
    )
    result = anomalies()
    assert len(result["items"]) > 0
    assert all(np.isfinite(row["score"]) for row in result["items"])


def test_real_forecast_checksums_and_definitions():
    paths = list((ROOT / "artifacts/forecasts").glob("*.json"))
    if not paths:
        pytest.skip("No real forecast issued")
    for path in paths:
        payload = json.loads(path.read_text())
        claimed = payload.pop("sha256")
        assert digest_json(payload) == claimed
        assert payload["horizon_days"] == 7
        assert payload["magnitude_threshold"] == 4.5
        assert all(0 <= cell["probability"] <= 1 for cell in payload["cells"])
        if "catalog_snapshot" in payload:
            frame = pd.read_parquet(ROOT / payload["catalog_snapshot"])
            assert digest_json(frame[["id", "raw_hash"]].values.tolist()) == payload["catalog_hash"]
