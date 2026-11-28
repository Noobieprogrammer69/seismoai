"""Read-only actual HTTP/geographic/artifact validation; run against the live local API."""

import hashlib
import json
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
        "global/status",
        "earthquakes?west=-180&east=180&south=-90&north=90&limit=10",
        "earthquakes?west=170&east=-170&south=-90&north=90&limit=10",
        "earthquakes?west=-180&east=180&south=70&north=90&limit=10",
        "global/faults?limit=12000",
        "global/faults/proximity?latitude=34&longitude=-118",
        "geography/plates",
        "countries/JPN/intelligence",
        "countries/RUS/intelligence",
        "countries/ATA/intelligence",
        "catalog/quality",
        "analysis/cross-section?start_latitude=10&start_longitude=120&end_latitude=10&end_longitude=128&width_km=100",
        "assistant?question=Which%20forecast%20model%20performed%20best%3F",
        "assistant?question=What%20are%20the%20nearest%20faults%20to%20Davao%3F",
        "aftershocks",
        "competition",
        "forecasts/latest",
        "system/status",
    ]
    results = []
    with httpx.Client(base_url="http://api:8000/api/", timeout=90) as client:
        for path in paths:
            start = time.perf_counter()
            r = client.get(path)
            results.append(
                {"path": path, "status": r.status_code, "seconds": round(time.perf_counter() - start, 3)}
            )
            r.raise_for_status()
            d = r.json()
            if path == "global/faults?limit=12000":
                assert len(d["features"]) == 9310
                assert all(
                    f["properties"]["structure_class"] == "fault_or_unclassified" for f in d["features"]
                )
                g = d["features"][0]
                detail = client.get("faults/" + str(g["id"]))
                detail.raise_for_status()
            if path == "competition":
                assert d["completed_windows"] == 0
                f = d["windows"][0]["forecast"]
                assert f["issued_at"] < f["valid_from"] < f["expires_at"]
                assert len(f["models"]) == 11
                for name, p in f["models"].items():
                    assert len(p["cells"]) == 24
                    assert all(0 <= c["probability"] <= 1 and c["expected_count"] >= 0 for c in p["cells"])
                    if not p["joint_simulation"]:
                        assert p["regional_probability"] is None
    before = json.loads((ROOT / "artifacts/recovery/global-before/reference-audit.json").read_text())
    changed = [
        name
        for name, sha in before["files"].items()
        if not (ROOT / name).exists() or hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != sha
    ]
    assert not changed, changed
    report = {
        "verified_at": utcnow().isoformat() + "Z",
        "routes": results,
        "preserved_model_and_experiment_files": len(before["files"]),
        "changed_files": changed,
        "prospective_outcomes": 0,
        "no_retraining": True,
    }
    write_json(ROOT / "artifacts/reports/global-api-validation.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
