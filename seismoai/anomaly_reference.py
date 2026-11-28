"""Anomaly fitting is an offline operation; public API requests only score saved models."""

import hashlib
import json
import time
from functools import lru_cache
from pathlib import Path

import joblib
from sklearn.ensemble import IsolationForest

from .config import ROOT
from .durable import save_joblib, write_json
from .features import FEATURES


def fit_reference(training_samples, directory, config):
    started = time.perf_counter()
    detector = IsolationForest(
        n_estimators=60, contamination=0.05, random_state=config["seed"], n_jobs=config["threads"]
    ).fit(training_samples[FEATURES])
    path = directory / "anomaly.joblib"
    save_joblib(path, detector)
    manifest = {
        "path": str(path.relative_to(ROOT)),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "samples": len(training_samples),
        "last_training_issue": str(training_samples.issuance.max()),
        "seconds": time.perf_counter() - started,
        "method": "Isolation Forest fitted to the chronological training segment only",
    }
    write_json(directory / "anomaly.json", manifest)
    return manifest


@lru_cache(maxsize=2)
def load_reference(path, checksum):
    path = Path(ROOT / path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError("Anomaly artifact checksum mismatch")
    return joblib.load(path)


def active_reference():
    pointer = ROOT / "artifacts/models/active.json"
    if not pointer.exists():
        return None
    version = json.loads(pointer.read_text())["version"]
    manifest_path = ROOT / "artifacts/models" / version / "anomaly.json"
    if not manifest_path.exists():
        return None
    manifest = json.loads(manifest_path.read_text())
    return load_reference(manifest["path"], manifest["sha256"]), manifest
