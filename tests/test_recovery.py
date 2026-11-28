import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from seismoai.durable import atomic_path, write_json
from seismoai.features import snapshot


def test_atomic_failure_preserves_committed_file(tmp_path):
    path = tmp_path / "state.json"
    write_json(path, {"completed": 3})
    with pytest.raises(RuntimeError):
        with atomic_path(path) as temporary:
            temporary.write_text("partial broken JSON")
            raise RuntimeError("Synthetic interruption")
    assert json.loads(path.read_text()) == {"completed": 3}


def test_atomic_archive_create_never_overwrites(tmp_path):
    path = tmp_path / "immutable.json"
    write_json(path, {"probability": 0.2}, replace=False)
    with pytest.raises(FileExistsError):
        write_json(path, {"probability": 0.9}, replace=False)
    assert json.loads(path.read_text()) == {"probability": 0.2}
    assert not list(tmp_path.glob("*.partial"))
    with pytest.raises(ValueError):
        write_json(path, {"invalid": float("nan")})
    assert json.loads(path.read_text()) == {"probability": 0.2}


def test_resource_gate_keeps_checkpoints(monkeypatch):
    from seismoai import resources

    monkeypatch.setattr(
        resources, "snapshot", lambda: {"available_mb": 100, "process_rss_mb": 400, "disk_free_gb": 100}
    )
    with pytest.raises(ValueError, match="Resource limit"):
        resources.check()


def test_jobs_recovered_without_restarting_training(monkeypatch, tmp_path):
    from seismoai import jobs
    from seismoai.db import IngestionJob, initialize, session

    initialize()
    with session() as db:
        db.add(
            IngestionJob(
                id="synthetic-interrupted-ingestion", status="running", details={"source": "synthetic-only"}
            )
        )

    monkeypatch.setattr(jobs, "ROOT", tmp_path)
    monkeypatch.setattr(jobs, "jobs", {})
    (tmp_path / "artifacts/reports").mkdir(parents=True)
    jobs.persist({"id": "synthetic-interrupted", "action": "train", "status": "running"})
    jobs.recover_interrupted()
    record = json.loads((tmp_path / "artifacts/reports/job-synthetic-interrupted.json").read_text())
    assert record["status"] == "interrupted"
    assert jobs.jobs[record["id"]]["status"] == "interrupted"
    with session() as db:
        assert db.get(IngestionJob, "synthetic-interrupted-ingestion").status == "interrupted"
    jobs.recover_interrupted()
    assert len(jobs.jobs) == 1


def test_neural_resume_matches_uninterrupted_training(frame, config, tmp_path, monkeypatch):
    from seismoai import deep

    monkeypatch.setattr(deep, "ROOT", tmp_path)
    monkeypatch.setattr(deep, "check", lambda: None)
    samples = pd.concat(
        [snapshot(frame, d, config) for d in pd.date_range("2019-01-01", periods=20, freq="7D")],
        ignore_index=True,
    )
    train = samples[samples.issuance < "2019-03-01"]
    early = samples[(samples.issuance >= "2019-03-01") & (samples.issuance < "2019-04-01")]
    cfg = config | {"epochs": 4, "hidden_size": 4, "sequence_length": 3, "batch_size": 16, "threads": 1}
    _, expected, _ = deep.train_sequence(samples, train, early, cfg, "gru", tmp_path / "complete.pt")
    deep.train_sequence(samples, train, early, cfg | {"epochs": 2}, "gru", tmp_path / "resumed.pt")
    _, actual, log = deep.train_sequence(
        samples, train, early, cfg, "gru", tmp_path / "resumed.pt", resume=True
    )
    np.testing.assert_allclose(actual, expected, atol=1e-7, rtol=0)
    assert log["epochs_completed"] == 4
    (tmp_path / "resumed.checkpoint.pt").write_bytes(b"synthetic corrupt checkpoint")
    _, fallback, _ = deep.train_sequence(
        samples, train, early, cfg, "gru", tmp_path / "resumed.pt", resume=True
    )
    np.testing.assert_allclose(fallback, expected, atol=1e-7, rtol=0)
    changed = samples.copy()
    changed.loc[0, "target"] = 1 - changed.loc[0, "target"]
    with pytest.raises(ValueError, match="identity mismatch"):
        deep.train_sequence(changed, train, early, cfg, "gru", tmp_path / "resumed.pt", resume=True)


def test_verification_versions_are_immutable():
    from sqlalchemy import text
    from sqlalchemy.exc import DatabaseError

    from seismoai.db import ForecastVerification, engine, initialize, session

    initialize()
    with session() as db:
        db.add(
            ForecastVerification(
                forecast_id="synthetic-revision-test", catalog_hash="a" * 64, result={"counts": [0]}
            )
        )
        db.add(
            ForecastVerification(
                forecast_id="synthetic-revision-test", catalog_hash="b" * 64, result={"counts": [1]}
            )
        )
    with pytest.raises(DatabaseError, match="immutable"):
        with engine.begin() as db:
            db.execute(
                text(
                    "UPDATE forecast_verifications SET result='{}' WHERE forecast_id='synthetic-revision-test'"
                )
            )


def test_new_forecast_archives_before_start_and_has_coherent_counts(tmp_path, monkeypatch):
    from seismoai import forecasting
    from seismoai.config import ROOT
    from seismoai.training import load_active

    if not (ROOT / "artifacts/models/active.json").exists():
        pytest.skip("Requires saved real data and trusted model artifacts")
    model = load_active()
    monkeypatch.setattr(forecasting, "ROOT", tmp_path)
    monkeypatch.setattr(forecasting, "load_active", lambda: model)
    (tmp_path / "artifacts/forecasts").mkdir(parents=True)
    result = forecasting.issue_forecast()
    assert pd.Timestamp(result["issued_at"]) < pd.Timestamp(result["valid_from"])
    assert pd.Timestamp(result["input_cutoff"]) < pd.Timestamp(result["issued_at"])
    assert result["inference_version"] == 2
    for cell in result["cells"]:
        assert cell["probability"] <= cell["expected_count"] + 1e-8
    assert Path(tmp_path / "artifacts/forecasts" / f"{result['id']}.json").exists()


def test_pipeline_resumes_only_incomplete_models(frame, config, tmp_path, monkeypatch):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression

    from seismoai import anomaly_reference, training

    monkeypatch.setattr(training, "ROOT", tmp_path)
    monkeypatch.setattr(anomaly_reference, "ROOT", tmp_path)
    monkeypatch.setattr(training, "check", lambda: {"available_mb": 2000})
    cfg = config | {"threads": 1}
    frame = frame.iloc[::5].copy()  # Sparse synthetic targets retain both classes in every split.
    samples = pd.concat(
        [snapshot(frame, d, cfg) for d in pd.date_range("2018-06-01", periods=60, freq="7D")],
        ignore_index=True,
    )
    directory = tmp_path / "data/features"
    directory.mkdir(parents=True)
    (tmp_path / "artifacts/reports").mkdir(parents=True)
    samples.to_parquet(directory / "samples.parquet", index=False)
    write_json(
        directory / "metadata.json",
        {"config": cfg, "dataset_hash": "synthetic-only", "last_issue": str(samples.issuance.max())},
    )
    original_rf = RandomForestClassifier.fit
    monkeypatch.setattr(
        RandomForestClassifier,
        "fit",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            RuntimeError("Synthetic interruption after completed LR")
        ),
    )
    with pytest.raises(RuntimeError, match="Synthetic interruption"):
        training.train("ml", cfg)
    run = next((tmp_path / "artifacts/models").iterdir())
    state = json.loads((run / "state.json").read_text())
    assert "logistic_regression" in state["completed_stages"]
    monkeypatch.setattr(RandomForestClassifier, "fit", original_rf)
    original_lr = LogisticRegression.fit

    def protected_fit(self, *args, **kwargs):
        if self.C == 0.1:
            pytest.fail("Completed logistic regression was retrained")
        return original_lr(self, *args, **kwargs)

    monkeypatch.setattr(LogisticRegression, "fit", protected_fit)
    report = training.train("ml", cfg, resume_version=run.name)
    assert report["version"] == run.name
    assert json.loads((run / "state.json").read_text())["status"] == "completed"
    before = (run / "bundle.joblib").stat().st_mtime_ns
    training.train("ml", cfg, resume_version=run.name)
    assert (run / "bundle.joblib").stat().st_mtime_ns == before


def test_catalog_revisions_create_append_only_verification_versions(frame, config, tmp_path, monkeypatch):
    from contextlib import contextmanager
    from datetime import datetime, timedelta

    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from seismoai import forecasting, journal
    from seismoai.db import Base, Forecast, ForecastVerification, digest_json
    from seismoai.features import cells

    local_engine = create_engine("sqlite:///" + str(tmp_path / "isolated-verification.db"))
    Base.metadata.create_all(local_engine)
    factory = sessionmaker(local_engine, expire_on_commit=False)

    @contextmanager
    def local_session():
        with factory.begin() as db:
            yield db

    monkeypatch.setattr(forecasting, "session", local_session)
    monkeypatch.setattr(journal, "session", local_session)
    monkeypatch.setattr(forecasting, "catalog", lambda: frame)
    start = datetime(2020, 1, 1)
    end = start + timedelta(days=7)
    payload = {
        "id": "synthetic-versioned-forecast",
        "model_id": "synthetic-statistic",
        "model_version": "synthetic-model",
        "issued_at": (start - timedelta(minutes=5)).isoformat() + "Z",
        "valid_from": start.isoformat() + "Z",
        "expires_at": end.isoformat() + "Z",
        "input_cutoff": (start - timedelta(days=1)).isoformat() + "Z",
        "bounds": config["bounds"],
        "cell_degrees": 3,
        "magnitude_threshold": 4.5,
        "horizon_days": 7,
        "cells": [c | {"probability": 0.2, "expected_count": 0.3} for c in cells(config)],
    }
    digest = digest_json(payload)
    payload["sha256"] = digest
    with local_session() as db:
        db.add(
            Forecast(
                id=payload["id"],
                issued_at=start - timedelta(minutes=5),
                expires_at=end,
                model_version="synthetic-model",
                payload=payload,
                digest=digest,
            )
        )
    assert len(forecasting.evaluate_expired()) == 1
    assert forecasting.evaluate_expired() == []
    revised = frame.copy()
    revised.loc[(revised.time >= start) & (revised.time < end), "raw_hash"] = "synthetic-revised-source"
    monkeypatch.setattr(forecasting, "catalog", lambda: revised)
    assert len(forecasting.evaluate_expired()) == 1
    with local_session() as db:
        assert len(db.scalars(select(ForecastVerification)).all()) == 2
        assert db.get(Forecast, payload["id"]).digest == digest
    result = journal.report()
    assert result["items"][0]["verification_versions"] == 2
    assert result["performance"][0]["disjoint_windows"] == 1
    assert result["status"] == "insufficient_evidence"
    monkeypatch.setattr(forecasting, "ROOT", tmp_path)
    archive = tmp_path / "artifacts/forecasts"
    archive.mkdir(parents=True)
    path = archive / (payload["id"] + ".json")
    path.write_text("{synthetic interrupted export")
    assert forecasting.recover_archive_files() == [payload["id"]]
    assert forecasting.recover_archive_files() == []
    assert json.loads(path.read_text())["sha256"] == digest
    assert len(list(archive.glob("*.corrupt-*"))) == 1
