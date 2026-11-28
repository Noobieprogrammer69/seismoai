import hashlib
import json
import uuid
from datetime import timedelta

import numpy as np
import pandas as pd
from sqlalchemy import select

from .config import ROOT, utcnow
from .db import Forecast, ForecastVerification, ProspectiveResult, digest_json, session
from .durable import atomic_path, write_json
from .evaluation import metrics
from .features import FEATURES, catalog, cell_events, cells, snapshot
from .science import occurrence_probability, rate_interval
from .training import baseline_predict, load_active


def predict(bundle, samples, return_members=False):
    predictions = baseline_predict(bundle["baseline"], samples, bundle["config"])
    name = bundle["selected"]
    needed = list(bundle["ensemble_weights"]) if name == "validation_ensemble" else [name]
    for model_name in needed:
        if model_name in predictions:
            continue
        if model_name in bundle["models"]:
            model = bundle["models"][model_name]
            if model_name == "poisson_boosting":
                expected = np.maximum(0, model.predict(samples[FEATURES]))
                raw = occurrence_probability(expected)
            else:
                raw = model.predict_proba(samples[FEATURES])[:, 1]
                expected = -np.log1p(-np.clip(raw, 0, 1 - 1e-7))
        elif model_name in bundle["deep"]:
            from .deep import load_predict

            raw = load_predict(bundle["deep"][model_name], samples)
            expected = -np.log1p(-np.clip(raw, 0, 1 - 1e-7))
        else:
            raise ValueError("Selected model is unavailable; retrain or roll back")
        calibrated = bundle["calibrators"][model_name].predict(raw)
        # A calibrated Bernoulli probability implies a Poisson mean only as an explicit assumption.
        # Preserve legacy artifact inference for fair retrospective comparisons.
        if bundle.get("schema_version", 1) >= 2:
            expected = -np.log1p(-np.clip(calibrated, 0, 1 - 1e-7))
        predictions[model_name] = (calibrated, expected)
    if name == "validation_ensemble":
        weights = bundle["ensemble_weights"]
        result = (
            sum(weights[n] * predictions[n][0] for n in weights),
            sum(weights[n] * predictions[n][1] for n in weights),
        )
    else:
        result = predictions[name]
    return (*result, predictions) if return_members else result


def issue_forecast():
    bundle = load_active() | {"schema_version": 2}
    bundle["baseline"] = bundle["baseline"] | {"distribution_version": 2}
    config = bundle["config"]
    frame = catalog()
    now = utcnow()
    valid_from = now + timedelta(minutes=5)
    catalog_hash = digest_json(frame[["id", "raw_hash"]].values.tolist())
    snapshot_path = ROOT / "artifacts/forecasts" / f"catalog-{catalog_hash}.parquet"
    if snapshot_path.exists():
        try:
            restored = pd.read_parquet(snapshot_path, columns=["id", "raw_hash"])
            if digest_json(restored.values.tolist()) != catalog_hash:
                raise ValueError("Snapshot checksum mismatch")
        except (ValueError, OSError):
            snapshot_path.rename(snapshot_path.with_suffix(".parquet.corrupt-" + uuid.uuid4().hex))
    if not snapshot_path.exists():
        try:
            with atomic_path(snapshot_path, replace=False) as temporary:
                frame.to_parquet(temporary, index=False)
        except FileExistsError:
            pass
    samples = snapshot(frame, valid_from, config, labels=False)
    # Sequence models receive the same temporal spacing and preprocessing as training.
    if bundle["selected"] in bundle["deep"] or bundle["selected"] == "validation_ensemble":
        length = config["sequence_length"]
        history = [
            snapshot(frame, valid_from - timedelta(days=config["step_days"] * i), config, labels=False)
            for i in reversed(range(length))
        ]
        sequence = pd.concat(history, ignore_index=True)
        p_all, e_all, members = predict(bundle, sequence, return_members=True)
        probability, expected = p_all[-len(samples) :], e_all[-len(samples) :]
    else:
        probability, expected, members = predict(bundle, samples, return_members=True)
    disagreement = np.std(np.column_stack([p[-len(samples) :] for p, _ in members.values()]), axis=1)
    if (
        not np.isfinite(probability).all()
        or np.any((probability < 0) | (probability > 1))
        or not np.isfinite(expected).all()
        or np.any(expected < 0)
    ):
        raise ValueError("Forecast validation failed")
    grid = cells(config)
    baseline_probability = baseline_predict(bundle["baseline"], samples, config)["stationary_poisson"][0]
    output = []
    for i, cell in enumerate(grid):
        # Parameter confidence interval only for the stationary baseline, not a universal uncertainty band.
        windows = bundle["baseline"]["training_windows"]
        n = bundle["baseline"]["rates"][cell["id"]] * windows
        interval = (
            rate_interval(round(n), windows * config["horizon_days"], config["horizon_days"])
            if bundle["selected"] == "stationary_poisson"
            else None
        )
        output.append(
            cell
            | {
                "probability": float(probability[i]),
                "baseline_probability": float(baseline_probability[i]),
                "probability_change_percentage_points": float(
                    100 * (probability[i] - baseline_probability[i])
                ),
                "expected_count": float(expected[i]),
                "member_probability_std": float(disagreement[i]),
                "expected_count_interval95": interval,
                "probability_interval95": occurrence_probability(interval).tolist() if interval else None,
            }
        )
    archived_at = utcnow()
    if archived_at >= valid_from:
        raise ValueError("Forecast computation exceeded its advance archival window; retry")
    payload = {
        "id": uuid.uuid4().hex,
        "issued_at": archived_at.isoformat() + "Z",
        "valid_from": valid_from.isoformat() + "Z",
        "expires_at": (valid_from + timedelta(days=config["horizon_days"])).isoformat() + "Z",
        "input_cutoff": (valid_from - timedelta(days=config["reporting_delay_days"])).isoformat() + "Z",
        "latest_catalog_event": frame.time.max().isoformat() + "Z",
        "model_id": bundle["selected"],
        "model_version": bundle["version"],
        "model_artifact_sha256": bundle["_artifact_sha256"],
        "inference_version": 2,
        "count_assumption": "Calibrated classifier members imply Poisson means; an ensemble is a mixture of member count distributions. Count calibration is unverified.",
        "explanation": {
            "observations": "Only event origins strictly before the input cutoff enter features. Revised historical solutions may contain later information.",
            "comparison": "Cell baseline is a stationary Poisson rate fitted on the training partition.",
            "interpretation": "Model associations do not identify physical earthquake causes or establish precursors.",
            "validation": "Retrospective evaluation; inspect V2 audit for corrected reporting-delay boundaries. No prospective skill demonstrated.",
        },
        "disagreement_members": list(members),
        "disagreement_interpretation": "Spread of available member probabilities; not a confidence interval or evidence of an imminent earthquake.",
        "region": config["name"],
        "bounds": config["bounds"],
        "cell_degrees": config["cell_degrees"],
        "magnitude_threshold": config["threshold"],
        "horizon_days": config["horizon_days"],
        "definition": f"Probability of at least one cataloged M{config['threshold']}+ earthquake per geographic cell over the next {config['horizon_days']} days.",
        "cells": output,
        "catalog_hash": catalog_hash,
        "catalog_snapshot": str(snapshot_path.relative_to(ROOT)),
        "training_data_hash": bundle["metadata"]["dataset_hash"],
        "uncertainty": "Conditional Poisson rate confidence intervals for stationary baseline only; excludes catalog incompleteness, nonstationarity and model uncertainty.",
        "status": "experimental_research",
        "completeness_status": "Unverified regional completeness; cataloged events only",
        "regional_probability": None,
        "regional_probability_reason": "Cell probabilities cannot be combined without assumptions about spatial dependence.",
    }
    payload["sha256"] = digest_json(payload)
    with session() as db:
        db.add(
            Forecast(
                id=payload["id"],
                issued_at=archived_at,
                expires_at=valid_from + timedelta(days=config["horizon_days"]),
                model_version=bundle["version"],
                payload=payload,
                digest=payload["sha256"],
            )
        )
    path = ROOT / "artifacts/forecasts" / (payload["id"] + ".json")
    write_json(path, payload, replace=False)
    return payload


def recover_archive_files():
    """The immutable database is canonical if a crash interrupted a JSON export."""
    recovered = []
    with session() as db:
        for forecast in db.scalars(select(Forecast)).yield_per(100):
            original = dict(forecast.payload)
            claimed = original.pop("sha256", None)
            if claimed != forecast.digest or digest_json(original) != forecast.digest:
                raise ValueError("Canonical forecast digest mismatch; do not repair from unverified data")
            path = ROOT / "artifacts/forecasts" / (forecast.id + ".json")
            valid = False
            if path.exists():
                try:
                    exported = json.loads(path.read_text())
                    exported_hash = exported.pop("sha256")
                    valid = exported_hash == forecast.digest and digest_json(exported) == forecast.digest
                except (ValueError, KeyError):
                    pass
            if not valid:
                if path.exists():
                    path.rename(path.with_suffix(".json.corrupt-" + uuid.uuid4().hex))
                write_json(path, forecast.payload, replace=False)
                recovered.append(forecast.id)
    return recovered


def evaluate_expired():
    frame = catalog()
    now = utcnow()
    evaluated = []
    with session() as db:
        existing = set(db.scalars(select(ProspectiveResult.forecast_id)).all())
        verified = set(
            db.execute(select(ForecastVerification.forecast_id, ForecastVerification.catalog_hash)).all()
        )
        forecasts = db.scalars(select(Forecast).where(Forecast.expires_at < now - timedelta(days=2))).all()
        for forecast in forecasts:
            payload = forecast.payload
            observed = frame[
                (frame.time >= pd.Timestamp(payload.get("valid_from", forecast.issued_at)).tz_localize(None))
                & (frame.time < forecast.expires_at)
                & (frame.magnitude >= payload["magnitude_threshold"])
            ]
            counts = np.array([len(cell_events(observed, cell)) for cell in payload["cells"]])
            w, s, e, n = payload["bounds"]
            observed = observed[
                (observed.longitude >= w)
                & (observed.longitude < e)
                & (observed.latitude >= s)
                & (observed.latitude < n)
            ]
            catalog_hash = digest_json(observed[["id", "raw_hash"]].sort_values("id").values.tolist())
            if (forecast.id, catalog_hash) in verified:
                continue
            p = [cell["probability"] for cell in payload["cells"]]
            expected = [cell["expected_count"] for cell in payload["cells"]]
            result = {
                "forecast_id": forecast.id,
                "catalog_hash": catalog_hash,
                "counts": counts.tolist(),
                "valid_from": payload.get("valid_from", payload["issued_at"]),
                "legacy_archive_timing": "valid_from" not in payload,
                "metrics": metrics(counts > 0, p, counts, expected),
                "status": "insufficient_evidence",
                "observed_events": int(counts.sum()),
                "note": "One forecast is not enough to assess skill; overlapping issue windows must be evaluated jointly. Observations are the revised catalog after a two-day reporting wait.",
            }
            if forecast.id not in existing:
                db.add(ProspectiveResult(forecast_id=forecast.id, result=result))
            db.add(ForecastVerification(forecast_id=forecast.id, catalog_hash=catalog_hash, result=result))
            evaluated.append(result)
    return evaluated


def rollback(version):
    from .db import ModelVersion

    with session() as db:
        row = db.get(ModelVersion, version)
        if not row:
            raise ValueError("Unknown model version")
        path = __import__("pathlib").Path(ROOT / row.artifact_path)
    if not path.exists():
        raise ValueError("Model artifacts are missing")
    pointer = {
        "version": version,
        "path": str(path.relative_to(ROOT)),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    write_json(ROOT / "artifacts/models/active.json", pointer)
    return pointer
