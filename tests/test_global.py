"""Global geometry, prospective boundaries and isolation; synthetic examples stay in tests."""

from datetime import datetime, timedelta
from types import SimpleNamespace

import pandas as pd
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from seismoai import geography, global_geology
from seismoai.config import ROOT


def test_display_dateline_split_preserves_short_trace():
    geometry = {"type": "LineString", "coordinates": [[179, 0], [-179, 0]]}
    out = global_geology.split_display(geometry)
    assert len(out["coordinates"]) == 2
    assert out["coordinates"][0][-1] == pytest.approx([180, 0])
    assert out["coordinates"][1][0] == pytest.approx([-180, 0])
    assert all(abs(a[0] - b[0]) <= 180 for line in out["coordinates"] for a, b in zip(line, line[1:]))
    reverse = global_geology.split_display({"type": "LineString", "coordinates": [[-179, 65], [179, 65]]})
    assert reverse["coordinates"][0][-1][0] == -180
    assert reverse["coordinates"][0][-1][1] > 65  # Actual geodesic bows poleward.


def test_longitude_sql_wraps_without_inverting_latitude():
    from seismoai.db import EarthquakeEvent

    query = str(select(EarthquakeEvent.id).where(geography.longitude_condition(170, -170)))
    assert " OR " in query
    assert " BETWEEN " in str(geography.longitude_condition(-180, 180))
    with pytest.raises(ValueError):
        geography.bounds_conditions((1, 20, 2, 10))


def test_regional_training_catalog_excludes_global_additions(tmp_path, monkeypatch, frame):
    from seismoai import features

    monkeypatch.delenv("SEISMOAI_CATALOG_SNAPSHOT", raising=False)
    monkeypatch.setattr(features, "ROOT", tmp_path)
    file = tmp_path / "data/processed/catalog.parquet"
    file.parent.mkdir(parents=True)
    other = frame.iloc[:1].copy()
    other["id"] = "synthetic-outside-region"
    other["latitude"] = 60
    other["longitude"] = -150
    pd.concat([frame, other]).to_parquet(file, index=False)
    actual = features.catalog()
    assert "synthetic-outside-region" not in set(actual.id)
    assert len(actual) == len(frame)


def test_prospective_schedule_never_backfills_or_overlaps():
    from seismoai.competition import next_start

    p = {"first_valid_from": "2026-01-02T00:00:00Z", "configuration": {"horizon_days": 7}}
    assert next_start(p, datetime(2026, 1, 1, 23)) == datetime(2026, 1, 2)
    assert next_start(p, datetime(2026, 1, 2)) == datetime(2026, 1, 9)
    assert next_start(p, datetime(2026, 1, 3), datetime(2026, 1, 9)) == datetime(2026, 1, 9)


def test_competition_tables_are_append_only():
    from seismoai.db import (
        CompetitionForecast,
        CompetitionProtocol,
        CompetitionVerification,
        initialize,
        session,
    )

    initialize()
    with session() as db:
        db.add(
            CompetitionProtocol(
                id="synthetic-test-protocol", created_at=datetime(2020, 1, 1), payload={"test_only": True}
            )
        )
        db.add(
            CompetitionForecast(
                id="synthetic-test-window",
                protocol_id="synthetic-test-protocol",
                issued_at=datetime(2020, 1, 1),
                valid_from=datetime(2020, 1, 2),
                expires_at=datetime(2020, 1, 9),
                payload={"test_only": True},
            )
        )
        db.add(
            CompetitionVerification(
                forecast_id="synthetic-test-window",
                catalog_hash="test",
                evaluated_at=datetime(2020, 1, 10),
                result={"test_only": True},
            )
        )
    for table in ("competition_protocols", "competition_forecasts", "competition_verifications"):
        with pytest.raises(IntegrityError), session() as db:
            db.execute(text(f"DELETE FROM {table}"))


def test_cross_section_geodesic_corridor_selects_actual_depths(monkeypatch):
    rows = [
        SimpleNamespace(latitude=0.1, longitude=0, depth=40),
        SimpleNamespace(latitude=2, longitude=0, depth=20),
        SimpleNamespace(latitude=0, longitude=0, depth=None),
    ]
    monkeypatch.setattr(geography, "rows_in", lambda *a, **k: (rows, False))
    import seismoai.api

    monkeypatch.setattr(seismoai.api, "event_json", lambda r: {"depth": r.depth})
    d = geography.cross_section([-1, 0], [1, 0], 25)
    assert len(d["events"]) == 1
    assert d["events"][0]["depth"] == 40
    assert d["events"][0]["along_km"] == pytest.approx(d["length_km"] / 2, abs=1e-3)
    assert d["events"][0]["cross_track_km"] == pytest.approx(11.0574, abs=0.001)
    assert d["candidate_limit_reached"] is False


@pytest.mark.skipif(
    not (ROOT / "data/manifests/global-faults.json").exists(), reason="Optional acquired global reference"
)
def test_real_global_data_inventory_and_proximity():
    d = global_geology.global_layer()
    assert len(d["features"]) == 9613
    assert len({f["id"] for f in d["features"]}) == len(d["features"])
    assert all(f["properties"]["catalog_name"] != "Bird 2003" for f in d["features"])
    import json

    raw = json.loads((ROOT / d["metadata"]["raw_path"]).read_text())
    source = [f for f in raw["features"] if f["properties"].get("catalog_name") != "Bird 2003"]
    for f, original in zip(d["features"], source, strict=True):
        p, supplied = f["properties"], original["properties"]
        if p["name_status"] == "named":
            assert p["source_name"] == supplied["name"]
        elif p["name_status"] == "group_only":
            assert p["source_name"] is None
            assert p["fault_system_name"] == supplied[p["name_source_field"]].strip()
            assert "segment " + p["segment_id"] in p["name"]
        else:
            assert p["name"] == "Mapped segment " + p["segment_id"]
            assert p["map_label"] == ""
    p = global_geology.proximity(34, -118, 3)
    assert p["items"][0]["distance_km"] == pytest.approx(2.50919593, abs=1e-5)
    assert all("source_catalog" in v for v in p["items"])
    assert len(geography.context("countries")["features"]) == 177
    assert len(geography.context("plates")["features"]) == 54


def test_catalog_quality_labels_acquisition_not_provider_delay(monkeypatch):
    monkeypatch.setattr(geography, "rows_in", lambda *a, **k: ([], False))
    d = geography.quality((-180, -90, 180, 90))
    assert d["mc_maxc"] is None and not d["cells"]["features"]
    assert "NOT provider publication" in d["first_seen_delay_hours"]["meaning"]
    assert d["forecast_support"]["status"] == "insufficient_forecast_evidence"


def test_grounded_assistant_refuses_exact_prediction():
    from seismoai.assistant import answer

    d = answer("When will the next earthquake occur?")
    assert "cannot establish" in d["paragraphs"][0]
    assert d["sources"] and len(d["query_hash"]) == 64


def test_geodesic_measurement_crosses_dateline_and_handles_poles():
    distance = geography.geodesic_line([179, 0], [-179, 0])
    assert distance["distance_km"] == pytest.approx(222.6389815865, abs=1e-6)
    lines = distance["geometry"]["features"][0]["geometry"]["coordinates"]
    assert all(abs(a[0] - b[0]) <= 180 for line in lines for a, b in zip(line, line[1:]))
    polar = geography.geodesic_line([0, 89], [180, 89])
    assert polar["distance_km"] == pytest.approx(223.387729829, abs=1e-6)


def test_new_api_global_routes_and_validation():
    from test_api import request

    for path in (
        "/api/earthquakes?west=170&east=-170",
        "/api/earthquakes?west=-180&east=180&south=80&north=90",
        "/api/catalog/quality?days=30",
        "/api/analysis/distance?a_lat=0&a_lon=179&b_lat=0&b_lon=-179",
        "/api/assistant?question=What%20does%20probability%20mean?",
    ):
        assert request("GET", path).status_code == 200
    assert (
        request(
            "GET",
            "/api/analysis/cross-section?start_latitude=100&start_longitude=1&end_latitude=0&end_longitude=2",
        ).status_code
        == 422
    )
    assert request("GET", "/api/geography/imaginary").status_code == 404


def test_published_movement_labels_do_not_turn_strike_slip_into_oblique_or_folds_into_faults():
    from seismoai.geology import movement_class, structure_class

    assert movement_class("Strike-Slip") == "strike-slip"
    assert movement_class("Reverse-Strike-Slip") == "oblique"
    assert movement_class("Subduction_Thrust") == "reverse"
    assert structure_class("Anticline") == "fold"
    assert structure_class("Syncline") == "fold"
    assert structure_class("Spreading_Ridge") == "ridge"
    assert movement_class(None) == "unspecified"


def test_global_sources_missing_processed_files_report_unavailable(tmp_path, monkeypatch):
    import json

    folder = tmp_path / "data/manifests"
    folder.mkdir(parents=True)
    for name in ("global-faults", "global-countries"):
        (folder / (name + ".json")).write_text(
            json.dumps({"processed_path": "data/processed/missing.geojson", "processed_sha256": "0" * 64})
        )
    monkeypatch.setattr(global_geology, "ROOT", tmp_path)
    monkeypatch.setattr(geography, "ROOT", tmp_path)
    global_geology.global_layer.cache_clear()
    geography.context.cache_clear()
    try:
        assert global_geology.global_layer()["available"] is False
        assert geography.context("countries")["available"] is False
    finally:
        global_geology.global_layer.cache_clear()
        geography.context.cache_clear()


def test_assistant_without_trained_comparison_does_not_invent_ranking(tmp_path, monkeypatch):
    from seismoai import assistant

    monkeypatch.setattr(assistant, "ROOT", tmp_path)
    d = assistant.answer("Which forecast model performed best?")
    assert "No saved corrected model comparison" in d["paragraphs"][0]
    assert "test_brier" not in str(d)


def test_prospective_verification_rejects_stale_or_wrong_scope_data(config):
    from seismoai.prospective_quality import supported

    now = datetime(2026, 1, 20, 12)
    job = SimpleNamespace(
        status="completed",
        started_at=now - timedelta(minutes=2),
        finished_at=now - timedelta(minutes=1),
        details={
            "provider": "USGS",
            "start": "1900-01-01",
            "end": now.isoformat(),
            "query": {
                "minlongitude": 115,
                "maxlongitude": 129,
                "minlatitude": 3,
                "maxlatitude": 23,
                "minmagnitude": 4,
            },
        },
    )
    assert supported(job, config, now, now.isoformat() + "Z", datetime(2026, 1, 1))
    job.finished_at = now - timedelta(hours=1)
    assert not supported(job, config, now, now.isoformat() + "Z", datetime(2026, 1, 1))
    job.finished_at = now
    job.details["query"]["minmagnitude"] = 6
    assert not supported(job, config, now, now.isoformat() + "Z", datetime(2026, 1, 1))
    job.details["query"]["minmagnitude"] = 4
    job.details["query"]["minlongitude"] = -124
    job.details["query"]["maxlongitude"] = -113
    assert not supported(job, config, now, now.isoformat() + "Z", datetime(2026, 1, 1))
