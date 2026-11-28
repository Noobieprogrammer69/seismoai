"""Read-only probes of actual source coverage, separate models and the live API."""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

from seismoai.config import ROOT, utcnow
from seismoai.durable import write_json


def main():
    paths = (
        "global/faults/coverage",
        "geology/efsm20/status",
        "geology/efsm20",
        "geology/efsm20?west=170&east=-170",
        "countries/ISL/intelligence",
        "countries/ZAF/intelligence",
        "global/faults?limit=12000",
    )
    results, payloads = [], {}
    with httpx.Client(base_url="http://api:8000/api/", timeout=90) as client:
        for path in paths:
            started = time.perf_counter()
            response = client.get(path)
            response.raise_for_status()
            payloads[path] = response.json()
            results.append(
                {
                    "route": path,
                    "status": response.status_code,
                    "seconds": round(time.perf_counter() - started, 3),
                }
            )
    coverage = payloads[paths[0]]
    assert coverage["countries_checked"] == 177
    assert coverage["countries_with_records"] == 106 and coverage["countries_without_records"] == 71
    assert coverage["completeness"] == "not_established"
    models = payloads[paths[2]]
    assert models["available"] and len(models["features"]) == 1248
    assert models["metadata"]["license"] == "CC BY 4.0"
    assert all(
        f["properties"]["geometry_role"] == "modeled_top_edge_horizontal_projection"
        for f in models["features"]
    )
    assert payloads[paths[3]]["features"] == []
    iceland = payloads[paths[4]]
    assert iceland["mapped_fault_segments"] == 0 and iceland["regional_fault_models"]["count"] == 8
    assert iceland["forecast_status"] == "insufficient_forecast_evidence"
    assert payloads[paths[5]]["mapped_fault_segments"] == 0
    traces = payloads[paths[6]]
    assert len(traces["features"]) == 9310 and not traces["truncated"]
    assert not any(str(f["id"]).startswith("efsm20:") for f in traces["features"])
    report = {
        "verified_at": utcnow().isoformat() + "Z",
        "routes": results,
        "gem_default_traces": len(traces["features"]),
        "countries_with_source_records": 106,
        "countries_without_source_records": 71,
        "completeness": "not_established",
        "efsm20_separate_model_edges": len(models["features"]),
        "iceland": {"gem_land_intersections": 0, "efsm20_land_intersections": 8},
        "no_retraining": True,
        "no_protected_input_redownload": True,
    }
    write_json(ROOT / "artifacts/reports/fault-coverage-api-validation.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
