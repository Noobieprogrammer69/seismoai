import asyncio

import httpx
import pytest

from seismoai.api import app
from seismoai.db import initialize


def request(method, path, **kwargs):
    initialize()

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(run())


def test_health():
    response = request("GET", "/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "not guaranteed predictions" in response.json()["disclaimer"]


def test_location_intelligence_and_validation():
    response = request("GET", "/api/location/intelligence?latitude=7.11&longitude=125.63&radius_km=100")
    assert response.status_code == 200
    assert response.json()["forecast"]["available"] is False
    assert all(e["distance_km"] <= 100 for e in response.json()["events"])
    assert request("GET", "/api/location/intelligence?latitude=100&longitude=125").status_code == 422


def test_journal_route_precedes_identifier_route():
    response = request("GET", "/api/forecasts/journal")
    assert response.status_code == 200
    assert "items" in response.json()


@pytest.mark.parametrize(
    "path",
    [
        "/api/earthquakes?limit=0",
        "/api/earthquakes?min_magnitude=20",
        "/api/earthquakes?west=130&east=130",
        "/api/earthquakes/nearby?latitude=91&longitude=125",
        "/api/earthquakes/nearby?latitude=7&longitude=125&radius_km=9000",
    ],
)
def test_validation(path):
    assert request("GET", path).status_code == 422


def test_missing_event():
    response = request("GET", "/api/earthquakes/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["message"] == "Earthquake not found"


def test_admin_disabled(monkeypatch):
    monkeypatch.delenv("SEISMOAI_ADMIN_TOKEN", raising=False)
    assert request("POST", "/api/admin/training/start").status_code == 503


def test_admin_unauthorized(monkeypatch):
    monkeypatch.setenv("SEISMOAI_ADMIN_TOKEN", "synthetic-admin-token-only-for-tests")
    assert request("POST", "/api/admin/training/start").status_code == 401


def test_secured_background_job(monkeypatch):
    from seismoai import api

    monkeypatch.setenv("SEISMOAI_ADMIN_TOKEN", "synthetic-admin-token-only-for-tests")
    monkeypatch.setattr(
        api, "submit", lambda action: {"id": "synthetic-job", "action": action, "status": "queued"}
    )
    response = request(
        "POST",
        "/api/admin/backtesting/start",
        headers={"Authorization": "Bearer synthetic-admin-token-only-for-tests"},
    )
    assert response.status_code == 200
    assert response.json()["action"] == "backtest"


def test_fault_layer_contains_verified_data_or_honest_unavailable_state():
    payload = request("GET", "/api/faults").json()
    if payload["available"]:
        assert payload["metadata"]["license"] == "CC BY-SA 4.0"
        assert payload["metadata"]["processed_sha256"]
        assert all(f["geometry"]["type"] in ("LineString", "MultiLineString") for f in payload["features"])
    else:
        assert payload["features"] == [] and payload["reason"]


def test_unknown_region():
    assert request("GET", "/api/regions/unknown/statistics").status_code == 404


def test_export_safe_csv():
    response = request("GET", "/api/export/earthquakes.csv")
    assert response.status_code == 200
    assert response.text.startswith("id,time,latitude")


def test_analysis_bounds_and_date_validation():
    for path in [
        "/api/analysis?west=130&east=120",
        "/api/analysis?start=2025-01-01&end=2024-01-01",
        "/api/analysis?south=100",
    ]:
        assert request("GET", path).status_code == 422


def test_historical_filters_use_real_scope(monkeypatch):
    import pandas as pd

    from seismoai import analysis as module

    # Synthetic fixture only: two in-region events in separate years, one outside.
    frame = pd.DataFrame(
        {
            "time": pd.to_datetime(["2020-01-01", "2021-01-01", "2021-01-02"]),
            "latitude": [7, 7, 40],
            "longitude": [125, 125, 125],
            "magnitude": [4.5, 5, 5],
            "depth": [10, None, 20],
        }
    )
    monkeypatch.setattr(module, "catalog", lambda: frame)
    result = module.historical_analysis((124, 5, 128, 9), "2021-01-01", "2022-01-01")
    assert result["records"] == 1
    assert result["monthly"] == [{"date": "2021-01", "count": 1}]
    assert result["scatter"] == []  # Missing depth does not become a false zero-depth point.
    empty = module.historical_analysis((124, 5, 128, 9), "2030-01-01", None)
    assert empty["records"] == 0
    assert empty["coverage"] == []


def test_missing_experiment_and_dataset_inventory():
    assert request("GET", "/api/experiments/does-not-exist").status_code == 404
    response = request("GET", "/api/data/datasets")
    assert response.status_code == 200
    assert isinstance(response.json()["items"], list)


def test_dataset_inventory_ignores_checkpoints_and_invalid_json(tmp_path, monkeypatch):
    import json

    from seismoai import api

    folder = tmp_path / "data/manifests"
    folder.mkdir(parents=True)
    (folder / "dataset.json").write_text(
        json.dumps(
            {
                "provider": "SYNTHETIC TEST ONLY",
                "record_count": 2,
                "downloaded_at": "2025-01-01T00:00:00+00:00",
            }
        )
    )
    (folder / "checkpoint.json").write_text('{"completed":true}')
    (folder / "invalid.json").write_text("not valid JSON")
    (folder / "array.json").write_text("[]")
    monkeypatch.setattr(api, "ROOT", tmp_path)
    result = request("GET", "/api/data/datasets")
    assert result.status_code == 200
    assert [row["name"] for row in result.json()["items"]] == ["dataset.json"]
