"""Source presence is distinct from completeness, and model edges from surface traces."""

import hashlib
import json

import pytest

from seismoai import efsm20, fault_coverage, geography, global_geology
from seismoai.config import ROOT


def test_unavailable_inventory_is_unknown_not_zero(monkeypatch):
    country = {
        "type": "Feature",
        "id": "TEST",
        "properties": {"name": "SYNTHETIC TEST ONLY"},
        "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
    }
    monkeypatch.setattr(fault_coverage, "context", lambda _: {"available": True, "features": [country]})
    monkeypatch.setattr(fault_coverage, "global_layer", lambda: {"available": False})
    monkeypatch.setattr(fault_coverage, "country_count", lambda _: None)
    fault_coverage.coverage.cache_clear()
    try:
        d = fault_coverage.coverage()
        assert d["countries_with_records"] is None
        assert d["countries_without_records"] is None
        c = d["countries"][0]
        assert c["mapped_segments"] is None
        assert c["status"] == "inventory_unavailable"
        assert c["completeness"] == "not_established"
    finally:
        fault_coverage.coverage.cache_clear()


def test_missing_and_corrupt_model_context_reports_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(efsm20, "ROOT", tmp_path)
    efsm20.layer.cache_clear()
    efsm20.index.cache_clear()
    try:
        assert not efsm20.status()["available"]
        assert efsm20.query()["features"] == []
        folder = tmp_path / "data/manifests"
        folder.mkdir(parents=True)
        (folder / "efsm20.json").write_text("interrupted json")
        efsm20.layer.cache_clear()
        assert not efsm20.status()["available"]
        assert efsm20.country_count(None) is None
    finally:
        efsm20.layer.cache_clear()
        efsm20.index.cache_clear()


@pytest.mark.skipif(
    not (ROOT / "data/manifests/efsm20.json").exists(), reason="Optional acquired model context"
)
def test_actual_model_geometry_preserved_and_separate():
    d = efsm20.layer()
    assert d["available"] and len(d["features"]) == 1248
    m = d["metadata"]
    assert m["license"] == "CC BY 4.0"
    raw = ROOT / m["raw_path"]
    assert hashlib.sha256(raw.read_bytes()).hexdigest() == m["sha256"]
    assert hashlib.sha256((ROOT / m["notice_path"]).read_bytes()).hexdigest() == m["notice_sha256"]
    source = json.loads(raw.read_text())["features"]
    for original, f in zip(source, d["features"], strict=True):
        assert f["geometry"] == original["geometry"]
        assert all(f["properties"][key] == value for key, value in original["properties"].items())
        assert f["properties"]["geometry_role"] == "modeled_top_edge_horizontal_projection"
        assert f["properties"]["display_name"] == "EFSM20 source " + original["properties"]["idfs"]
    traces = global_geology.query(limit=12000)["features"]
    if global_geology.global_layer()["available"]:
        assert len(traces) == 9310
    assert not any(str(f["id"]).startswith("efsm20:") for f in traces)


@pytest.mark.skipif(
    not all(
        (ROOT / f"data/manifests/{name}.json").exists()
        for name in ("efsm20", "global-faults", "global-countries")
    ),
    reason="Optional acquired country and geological references",
)
def test_country_presence_gaps_remain_explicit():
    d = fault_coverage.coverage()
    assert d["countries_checked"] == 177
    assert d["countries_with_records"] == 106
    assert d["countries_without_records"] == 71
    iceland = fault_coverage.country_support("ISL")
    assert iceland["mapped_segments"] == 0
    assert iceland["status"] == "no_records_in_inventory"
    assert iceland["efsm20_source_models"] == 8
    assert iceland["completeness"] == "not_established"
    assert "not that faults are absent" in d["limitations"]


def test_new_geological_coverage_routes_and_extent_validation():
    from test_api import request

    for route in (
        "/api/global/faults/coverage",
        "/api/geology/efsm20/status",
        "/api/geology/efsm20?west=170&east=-170",
    ):
        assert request("GET", route).status_code == 200
    for args in ("west=10&east=10", "west=-181", "south=60&north=50"):
        assert request("GET", "/api/geology/efsm20?" + args).status_code == 422


def test_country_reports_model_counts_separately_from_mapped_faults(monkeypatch):
    if not geography.context("countries")["available"]:
        pytest.skip("Optional acquired countries")
    monkeypatch.setattr(geography, "rows_in", lambda *args, **kwargs: ([], False))
    d = geography.country("ISL")
    assert d["mapped_fault_segments"] == (0 if global_geology.global_layer()["available"] else None)
    assert "not mapped surface fault traces" in d["regional_fault_models"]["meaning"]
    assert d["forecast_status"] == "insufficient_forecast_evidence"
