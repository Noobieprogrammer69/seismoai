"""Analytic geometry fixtures and actual licensed-layer invariants; never catalog inserts."""

from datetime import datetime, timedelta

import pytest
from geographiclib.geodesic import Geodesic

from seismoai import geology


def part(a, b):
    line = Geodesic.WGS84.InverseLine(a[1], a[0], b[1], b[0])
    midpoint = line.Position(line.s13 / 2)
    return [(line, midpoint["lat2"], midpoint["lon2"])]


def test_wgs84_trace_minimum_is_interior_not_nearest_vertex():
    distance, point = geology.nearest_on_segments(1, 0, part((-1, 0), (1, 0)))
    assert distance == pytest.approx(110.574388558, abs=1e-6)
    assert point == pytest.approx([0, 0], abs=1e-6)


def test_geodesic_endpoint_and_on_trace():
    distance, point = geology.nearest_on_segments(0, 2, part((-1, 0), (1, 0)))
    assert distance == pytest.approx(111.319490793, abs=1e-6)
    assert point == pytest.approx([1, 0], abs=1e-6)
    distance, _ = geology.nearest_on_segments(0, 0, part((-1, 0), (1, 0)))
    assert distance < 1e-6


def test_geodesic_dateline():
    distance, point = geology.nearest_on_segments(1, 180, part((179, 0), (-179, 0)))
    assert distance == pytest.approx(110.574388558, abs=1e-6)
    assert abs(point[0]) == pytest.approx(180, abs=1e-6)


@pytest.mark.skipif(
    not (geology.ROOT / "data/manifests/gem-faults.json").exists(),
    reason="Optional licensed geology download",
)
def test_real_licensed_layers_and_nearest_trace():
    from shapely.geometry import shape

    layer = geology.layer("gem-faults")
    assert layer["available"] and layer["metadata"]["license"] == "CC BY-SA 4.0"
    assert len(layer["features"]) == 116
    assert all(shape(f["geometry"]).is_valid for f in layer["features"])
    assert {"West Valley Fault", "East Valley Fault"} <= {f["properties"]["name"] for f in layer["features"]}
    result = geology.proximity(7.111963, 125.62805, 5)
    assert result["items"][0]["name"] == "New Carmen Fault"
    assert result["items"][0]["distance_km"] == pytest.approx(8.282225, abs=1e-5)
    assert [v["distance_km"] for v in result["items"]] == sorted(v["distance_km"] for v in result["items"])
    assert result["measurement"]["features"][0]["geometry"]["coordinates"][0] == [125.62805, 7.111963]
    band = geology.band(result["items"][0]["id"], 5)
    assert shape(band["features"][0]["geometry"]).is_valid
    assert "NOT an official hazard boundary" in band["features"][0]["properties"]["meaning"]
    assert geology.layer("plate-boundaries")["metadata"]["license"] == "ODC-By 1.0"


def test_summary_comparison_excludes_current_window(monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace

    from seismoai import intelligence
    from seismoai.api import event_json

    now = datetime(2026, 1, 1, 12)

    def event(days):
        return SimpleNamespace(
            id=str(days),
            time=now - timedelta(days=days),
            magnitude=5.1,
            depth=10,
            latitude=7,
            longitude=125,
            updated=now,
            magnitude_type="mw",
            place="SYNTHETIC UNIT TEST",
            source="test",
            url="https://example.test",
            status="reviewed",
            quality={},
            event_type="earthquake",
            first_seen=now,
        )

    rows = [event(1), event(2), event(8), event(300)]

    class FakeDB:
        def scalars(self, _):
            return self

        def all(self):
            return rows

    @contextmanager
    def fake_session():
        yield FakeDB()

    monkeypatch.setattr(intelligence, "session", fake_session)
    monkeypatch.setattr(intelligence, "utcnow", lambda: now)
    result = intelligence.overview((116, 4, 128, 22), 7)
    assert result["count"] == 2
    assert result["reference_count"] == 2
    assert result["historical_expected"] == pytest.approx(2 / 364 * 7)
    assert result["strongest"] == event_json(rows[0])
    assert "not a significance test" in result["summaries"][0]


def test_geology_api_filters_and_missing_states():
    from test_api import request

    assert request("GET", "/api/faults/proximity?latitude=91&longitude=125").status_code == 422
    assert request("GET", "/api/faults/0/band?distance_km=51").status_code == 422
    assert request("GET", "/api/faults/does-not-exist").status_code == 404
    assert request("GET", "/api/intelligence/overview?west=130&east=120").status_code == 422
    assert request("GET", "/api/earthquakes?min_magnitude=6&max_magnitude=4").status_code == 422
    assert request("GET", "/api/earthquakes?min_depth=100&max_depth=10").status_code == 422
    assert request("GET", "/api/earthquakes/latest").status_code == 200
    assert request("GET", "/api/export/earthquakes.csv").status_code == 200


def test_missing_geology_remains_honest(tmp_path, monkeypatch):
    monkeypatch.setattr(geology, "ROOT", tmp_path)
    geology.layer.cache_clear()
    try:
        result = geology.layer("gem-faults")
        assert result["available"] is False and result["features"] == []
        assert "acquire_geology" in result["reason"]
    finally:
        geology.layer.cache_clear()
