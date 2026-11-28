"""Frozen prospective comparison: no refits, nonoverlapping windows, versioned verification."""

import hashlib
import json
import uuid
from datetime import datetime, timedelta

import joblib
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson
from sqlalchemy import select
from threadpoolctl import threadpool_limits

from .config import ROOT, utcnow
from .db import CompetitionForecast, CompetitionProtocol, CompetitionVerification, digest_json, session
from .durable import atomic_path, write_json
from .evaluation import metrics, paired_block_interval
from .features import FEATURES, catalog, cell_events, cells, snapshot
from .science import occurrence_probability
from .training import baseline_predict

DIRECTORY = ROOT / "artifacts/competition"


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identities():
    pointer = json.loads((ROOT / "artifacts/research/latest.json").read_text())
    directory = ROOT / pointer["directory"]
    if file_hash(directory / "report.json") != pointer["report_sha256"]:
        raise ValueError("Saved corrected comparison report is corrupt")
    return {
        str(p.relative_to(ROOT)): file_hash(p)
        for p in [
            *(
                directory / n
                for n in (
                    "report.json",
                    "candidates.joblib",
                    "etas.json",
                    "point-process.json",
                    "gru.pt",
                    "point-process.pt",
                )
            ),
            *(
                ROOT / f"seismoai/{n}.py"
                for n in (
                    "features",
                    "training",
                    "research_v2",
                    "etas",
                    "deep",
                    "point_process",
                    "competition",
                )
            ),
        ]
    }, directory


def register():
    hashes, directory = identities()
    report = json.loads((directory / "report.json").read_text())
    specification = {
        "configuration": report["configuration"],
        "artifact_and_code_hashes": hashes,
        "source_directory": str(directory.relative_to(ROOT)),
        "models": [
            "historical_frequency",
            "stationary_poisson",
            "smoothed_poisson",
            "recent_rate_mixture",
            "random_forest_reference",
            "random_forest_enriched",
            "poisson_residual",
            "negative_binomial",
            "gru",
            "regional_etas",
            "recurrent_point_process",
        ],
        "reference": "random_forest_reference",
        "simulation_catalogs": 128,
        "seed": 42,
        "schedule": "Nonoverlapping seven-day windows anchored at the first UTC midnight after registration; archive before valid_from. Late windows skipped, never backfilled.",
        "verification_delay_days": 7,
        "primary_metric": "paired mean Brier loss over identical cell-windows",
        "secondary_metrics": [
            "log_loss",
            "calibration",
            "pr_auc",
            "count_mae",
            "poisson_log_likelihood (conditional assumption)",
            "information_gain_binary_vs_poisson",
        ],
        "resampling": "Moving blocks of four weekly issuances, all cells together; 400 replicates, exploratory intervals until minimum evidence. No independent-cell significance claims.",
        "promotion": {
            "automatic": False,
            "minimum_completed_windows": 26,
            "minimum_positive_cell_windows": 50,
            "rule": "Fresh evidence review with multiplicity-adjusted comparisons and calibration checks required; this protocol does not automatically promote models.",
        },
        "data_support": "Philippine research rectangle, M4.5+, seven-day/3-degree grid only. MAXC does not certify completeness. Revised input versions fixed by saved snapshots; global monitoring is not global forecast validation.",
    }
    identity = digest_json(specification)
    with session() as db:
        prior = db.get(CompetitionProtocol, identity)
        if prior:
            return prior.payload
        now = utcnow()
        payload = specification | {
            "id": identity,
            "registered_at": now.isoformat() + "Z",
            "first_valid_from": (
                datetime.combine(now.date(), datetime.min.time()) + timedelta(days=1)
            ).isoformat()
            + "Z",
        }
        payload["sha256"] = digest_json(payload)
        db.add(CompetitionProtocol(id=identity, created_at=now, payload=payload))
    write_json(DIRECTORY / "protocols" / f"{identity}.json", payload, replace=False)
    return payload


def active_protocol():
    with session() as db:
        row = db.scalar(select(CompetitionProtocol).order_by(CompetitionProtocol.created_at.desc()).limit(1))
    if row is None:
        raise ValueError("Register the prospective protocol before issuing forecasts")
    p = dict(row.payload)
    checksum = p.pop("sha256")
    if digest_json(p) != checksum:
        raise ValueError("Protocol integrity failure")
    return row.payload


def next_start(protocol, now, prior_expiration=None):
    start = datetime.fromisoformat(protocol["first_valid_from"].rstrip("Z"))
    step = timedelta(days=protocol["configuration"]["horizon_days"])
    if prior_expiration is not None:
        start = max(start, prior_expiration)
    while start <= now + timedelta(minutes=5):
        start += step
    return start


def issue():
    from . import etas, point_process
    from .deep import load_predict
    from .research_v2 import EXTRA, augment
    from .resources import check

    check()
    protocol = active_protocol()
    hashes, directory = identities()
    if hashes != protocol["artifact_and_code_hashes"]:
        raise ValueError("Code/model identity changed; register a new protocol before inference")
    now = utcnow()
    with session() as db:
        existing = db.scalar(
            select(CompetitionForecast)
            .where(CompetitionForecast.protocol_id == protocol["id"])
            .order_by(CompetitionForecast.valid_from.desc())
            .limit(1)
        )
    if existing and now < existing.valid_from:
        return existing.payload  # Idempotent restart before the pending window.
    valid_from = next_start(protocol, now, existing.expires_at if existing else None)
    cfg = protocol["configuration"]
    cutoff = valid_from - timedelta(days=cfg["reporting_delay_days"])
    if cutoff > now:
        return {
            "status": "not_due",
            "next_valid_from": valid_from.isoformat() + "Z",
            "earliest_issuance": cutoff.isoformat() + "Z",
            "reason": "Future input cutoff has not arrived",
        }
    frame = catalog()
    frame = frame[(frame.time < cutoff) & (frame.first_seen <= pd.Timestamp(now))].copy()
    if frame.empty:
        raise ValueError("No eligible acquired observations")
    data_hash = digest_json(frame[["id", "raw_hash"]].sort_values("id").values.tolist())
    path = DIRECTORY / "inputs" / f"{data_hash}.parquet"
    if not path.exists():
        with atomic_path(path, replace=False) as temporary:
            frame.to_parquet(temporary, index=False)
    bundle = joblib.load(directory / "candidates.joblib")
    if bundle["config"] != cfg:
        raise ValueError("Candidate configuration differs from frozen protocol")
    samples = snapshot(frame, valid_from, cfg, labels=False)
    samples = augment(frame, samples, cfg)
    predictions = baseline_predict(bundle["baseline"], samples, cfg)
    with threadpool_limits(2):
        for name, features in [
            ("random_forest_reference", FEATURES),
            ("random_forest_enriched", FEATURES + EXTRA),
        ]:
            raw = bundle["models"][name].predict_proba(samples[features])[:, 1]
            p = bundle["calibrators"][name].predict(raw)
            predictions[name] = (p, -np.log1p(-np.clip(p, 0, 1 - 1e-7)))
        mean = bundle["models"]["poisson_residual"].predict(
            samples[FEATURES + EXTRA], predictions["stationary_poisson"][1]
        )
        predictions["poisson_residual"] = (occurrence_probability(mean), mean)
        mean = predictions["stationary_poisson"][1]
        size = bundle["negative_binomial_size"]
        predictions["negative_binomial"] = (
            1 - nbinom.pmf(0, size, size / (size + np.maximum(mean, 1e-10))),
            mean,
        )
        history = pd.concat(
            [
                snapshot(frame, valid_from - timedelta(days=cfg["step_days"] * i), cfg, labels=False)
                for i in reversed(range(cfg["sequence_length"]))
            ],
            ignore_index=True,
        )
        p = bundle["calibrators"]["gru"].predict(load_predict(bundle["gru"], history))[-len(samples) :]
        predictions["gru"] = (p, -np.log1p(-np.clip(p, 0, 1 - 1e-7)))
    simulations = {}
    for name, spec_path, generator in [
        ("regional_etas", "etas.json", etas.simulate),
        ("recurrent_point_process", "point-process.json", point_process.simulate),
    ]:
        spec = json.loads((directory / spec_path).read_text())
        catalogs = generator(
            spec,
            frame,
            cutoff,
            cfg["horizon_days"] + cfg["reporting_delay_days"],
            repeats=protocol["simulation_catalogs"],
            seed=protocol["seed"],
        )
        summary = etas.summarize(
            catalogs, cfg, start_days=cfg["reporting_delay_days"], horizon_days=cfg["horizon_days"]
        )
        predictions[name] = (summary["probability"], summary["expected_count"])
        simulations[name] = {
            "regional_probability": summary["regional_probability"],
            "regional_expected_count": summary["regional_expected_count"],
            "count_interval95": summary["count_interval95"].tolist(),
            "catalogs": len(catalogs),
            "meaning": "Conditional simulation uncertainty, excluding parameter and catalog uncertainty",
        }
    grid = cells(cfg)
    output = {}
    for name in protocol["models"]:
        p, e = predictions[name]
        if (
            len(p) != len(grid)
            or not np.isfinite(p).all()
            or np.any((p < 0) | (p > 1))
            or not np.isfinite(e).all()
            or np.any(e < 0)
        ):
            raise ValueError("Invalid competition prediction; no window archived")
        output[name] = {
            "cells": [
                cell | {"probability": float(p[i]), "expected_count": float(e[i])}
                for i, cell in enumerate(grid)
            ],
            "joint_simulation": simulations.get(name),
            "regional_probability": simulations.get(name, {}).get("regional_probability"),
            "count_assumption": "Classifiers imply Poisson means; historical frequency expectation is not a Poisson distribution. NB uses frozen dispersion. Generative members use simulated count catalogs.",
        }
    archived_at = utcnow()
    if archived_at >= valid_from:
        raise ValueError("Missed archival deadline; no retrospective issue permitted")
    payload = {
        "id": uuid.uuid4().hex,
        "protocol_id": protocol["id"],
        "issued_at": archived_at.isoformat() + "Z",
        "valid_from": valid_from.isoformat() + "Z",
        "expires_at": (valid_from + timedelta(days=cfg["horizon_days"])).isoformat() + "Z",
        "input_cutoff": cutoff.isoformat() + "Z",
        "data_hash": data_hash,
        "input_snapshot": str(path.relative_to(ROOT)),
        "models": output,
        "configuration": cfg,
        "artifact_and_code_hashes": hashes,
        "data_support": protocol["data_support"],
        "status": "experimental_prospective_research",
    }
    payload["sha256"] = digest_json(payload)
    with session() as db:
        db.add(
            CompetitionForecast(
                id=payload["id"],
                protocol_id=protocol["id"],
                issued_at=archived_at,
                valid_from=valid_from,
                expires_at=valid_from + timedelta(days=cfg["horizon_days"]),
                payload=payload,
            )
        )
    write_json(DIRECTORY / "windows" / f"{payload['id']}.json", payload, replace=False)
    return {
        "status": "archived",
        "id": payload["id"],
        "valid_from": payload["valid_from"],
        "models": len(output),
        "cells": len(grid),
    }


def evaluate():
    protocol = active_protocol()
    frame = catalog()
    evaluated = []
    with session() as db:
        windows = db.scalars(
            select(CompetitionForecast).where(
                CompetitionForecast.protocol_id == protocol["id"],
                CompetitionForecast.expires_at
                < utcnow() - timedelta(days=protocol["verification_delay_days"]),
            )
        ).all()
        for row in windows:
            payload = row.payload
            target = frame[
                (frame.time >= row.valid_from)
                & (frame.time < row.expires_at)
                & (frame.magnitude >= payload["configuration"]["threshold"])
            ]
            counts = np.asarray([len(cell_events(target, c)) for c in cells(payload["configuration"])])
            digest = digest_json(target[["id", "raw_hash"]].sort_values("id").values.tolist())
            if db.get(CompetitionVerification, (row.id, digest)):
                continue
            scores = {}
            base = payload["models"]["stationary_poisson"]["cells"]
            baseline = metrics(counts > 0, [c["probability"] for c in base])
            for name, item in payload["models"].items():
                p = np.asarray([c["probability"] for c in item["cells"]])
                expected = np.asarray([c["expected_count"] for c in item["cells"]])
                score = metrics(counts > 0, p, counts, expected, baseline["brier"])
                score["information_gain_binary_vs_poisson"] = baseline["log_loss"] - score["log_loss"]
                if name == "negative_binomial":
                    bundle = joblib.load(ROOT / protocol["source_directory"] / "candidates.joblib")
                    size = bundle["negative_binomial_size"]
                    low, high = nbinom.ppf(
                        [0.025, 0.975], size, (size / (size + np.maximum(expected, 1e-10)))[:, None]
                    ).T
                    score["count_interval_coverage95_native"] = float(
                        np.mean((counts >= low) & (counts <= high))
                    )
                elif item["joint_simulation"]:
                    interval = np.asarray(item["joint_simulation"]["count_interval95"])
                    score["count_interval_coverage95_native"] = float(
                        np.mean((counts >= interval[:, 0]) & (counts <= interval[:, 1]))
                    )
                else:
                    score["count_interval_coverage95_native"] = (
                        None
                        if name == "historical_frequency"
                        else float(
                            np.mean(
                                (counts >= poisson.ppf(0.025, expected))
                                & (counts <= poisson.ppf(0.975, expected))
                            )
                        )
                    )
                scores[name] = score
            result = {
                "forecast_id": row.id,
                "catalog_hash": digest,
                "counts": counts.tolist(),
                "models": scores,
                "verification_delay_days": protocol["verification_delay_days"],
                "limitations": "Preferred revised catalog, no deletion/withdrawal reconciliation; metrics are conditional on acquired observations. Simulation intervals exclude parameter uncertainty. Joint cells are not independent.",
            }
            db.add(
                CompetitionVerification(
                    forecast_id=row.id, catalog_hash=digest, evaluated_at=utcnow(), result=result
                )
            )
            evaluated.append(row.id)
    return {
        "evaluated": evaluated,
        "status": "insufficient_evidence" if not evaluated else "new_verification_versions",
    }


def status():
    with session() as db:
        protocols = db.scalars(
            select(CompetitionProtocol).order_by(CompetitionProtocol.created_at.desc())
        ).all()
        windows = db.scalars(
            select(CompetitionForecast).order_by(CompetitionForecast.valid_from.desc()).limit(200)
        ).all()
        verifications = db.scalars(
            select(CompetitionVerification).order_by(CompetitionVerification.evaluated_at)
        ).all()
    latest = {v.forecast_id: v.result for v in verifications}
    items = [{"forecast": w.payload, "verification": latest.get(w.id)} for w in windows]
    scores = {}
    if protocols:
        completed = [
            i for i in items if i["verification"] and i["forecast"]["protocol_id"] == protocols[0].id
        ]
        for name in protocols[0].payload["models"]:
            if not completed:
                break
            observed = np.concatenate([np.array(i["verification"]["counts"]) > 0 for i in completed])
            predicted = np.concatenate(
                [[c["probability"] for c in i["forecast"]["models"][name]["cells"]] for i in completed]
            )
            reference = np.concatenate(
                [
                    [c["probability"] for c in i["forecast"]["models"]["random_forest_reference"]["cells"]]
                    for i in completed
                ]
            )
            issuance = np.concatenate(
                [[i["forecast"]["valid_from"]] * len(i["verification"]["counts"]) for i in completed]
            )
            scores[name] = metrics(observed, predicted) | {
                "versus_reference": paired_block_interval(observed, reference, predicted, issuance)
            }
    return {
        "protocols": [p.payload for p in protocols],
        "windows": items,
        "completed_windows": sum(i["verification"] is not None for i in items),
        "scores": scores,
        "status": "insufficient_prospective_evidence",
        "promotion": "disabled; minimum sample and fresh evidence review required",
    }
