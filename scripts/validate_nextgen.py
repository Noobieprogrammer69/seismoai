"""Read-only live checks for the unified Earth workspace's new scientific endpoints."""

import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

from seismoai.config import ROOT, utcnow
from seismoai.durable import write_json


def main():
    paths = [
        "health",
        "earthquakes/us6000jllz",
        "earthquakes/us6000jllz/products",
        "earthquakes/us6000jllz/revisions",
        "research/aftershock-benchmark",
        "data/datasets",
        "forecasts/latest",
        "competition",
    ]
    routes = []
    with httpx.Client(
        base_url=os.environ.get("SEISMOAI_VALIDATION_API", "http://api:8000/api/"), timeout=90
    ) as client:
        for path in paths:
            tick = time.perf_counter()
            response = client.get(path)
            response.raise_for_status()
            data = response.json()
            routes.append(
                {"path": path, "status": response.status_code, "seconds": time.perf_counter() - tick}
            )
            if path.endswith("/products"):
                assert data["available"], data
                kinds = {p["type"] for p in data["products"]}
                assert {"shakemap", "dyfi", "losspager", "finite-fault", "moment-tensor"} <= kinds
                metadata = data["metadata"]
                assert (
                    hashlib.sha256((ROOT / metadata["raw_path"]).read_bytes()).hexdigest()
                    == metadata["sha256"]
                )
            if path.endswith("/revisions"):
                assert data["items"] and "not original publication history" in data["meaning"]
            if path == "research/aftershock-benchmark":
                assert data["available"] and not data["retrained"] and not data["promoted"]
                assert data["protocol"]["final_test_period_used"] is False
                assert len(data["sequences"]) == 5
                for row in data["scores"]:
                    assert row["sequence_windows"] == 5
                    assert 0 <= row["etas"]["brier"] <= 1
            if path == "competition":
                assert data["completed_windows"] == 0
        missing = client.get("earthquakes/unknown-nextgen-event/products")
        assert missing.status_code == 404
    protected = json.loads((ROOT / "artifacts/recovery/global-before/reference-audit.json").read_text())
    changed = [
        name
        for name, expected in protected["files"].items()
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected
    ]
    assert not changed, changed
    report = {
        "verified_at": utcnow().isoformat() + "Z",
        "routes": routes,
        "unknown_event_product_status": 404,
        "protected_model_and_experiment_files": len(protected["files"]),
        "changed_protected_files": changed,
        "new_training_or_promotion": False,
        "prospective_outcomes": 0,
    }
    write_json(ROOT / "artifacts/reports/nextgen-api-validation.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
