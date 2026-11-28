"""Saved-location observations use isolated, synthetic test catalogs only."""

from datetime import datetime, timedelta

import pytest
from geographiclib.geodesic import Geodesic
from sqlalchemy import create_engine, func, insert, select
from sqlalchemy.orm import sessionmaker

from seismoai import location
from seismoai.db import EarthquakeEvent

CUTOFF = datetime(2026, 6, 15, 12, 0, 0, 123456)


def event(identifier, at, latitude=0, longitude=0, magnitude=5, event_type="earthquake"):
    return {
        "id": "synthetic-location-" + identifier,
        "time": at,
        "updated": at,
        "first_seen": at,
        "latitude": latitude,
        "longitude": longitude,
        "depth": 10,
        "magnitude": magnitude,
        "event_type": event_type,
        "source": "SYNTHETIC TEST ONLY",
        "raw_hash": "synthetic-location-" + identifier,
    }


@pytest.fixture
def catalog(monkeypatch, tmp_path):
    engine = create_engine("sqlite://")
    EarthquakeEvent.__table__.create(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(location, "session", factory)
    monkeypatch.setattr(location, "ROOT", tmp_path)
    monkeypatch.setattr(location, "utcnow", lambda: CUTOFF)
    yield factory
    engine.dispose()


def add(catalog, *rows):
    with catalog.begin() as db:
        db.execute(insert(EarthquakeEvent), list(rows))


def test_future_origins_excluded_from_all_location_summaries(catalog, monkeypatch):
    captures = []

    def now():
        captures.append(CUTOFF)
        return CUTOFF

    monkeypatch.setattr(location, "utcnow", now)
    ancient = CUTOFF - timedelta(days=365 * 10 + 1)
    reference = CUTOFF - timedelta(days=400)
    add(
        catalog,
        event("cutoff", CUTOFF, longitude=0.04, magnitude=4.5),
        event("recent", CUTOFF - timedelta(days=2), longitude=0.03),
        event("reference", reference, longitude=0.02, magnitude=5.5),
        event("ancient", ancient, longitude=0.01, magnitude=6),
        event("future-microsecond", CUTOFF + timedelta(microseconds=1), magnitude=9),
        event("future-year", CUTOFF + timedelta(days=365), magnitude=9.4),
        event("non-earthquake", CUTOFF, event_type="quarry blast"),
    )

    result = location.analyze(0, 0, 100)

    assert captures == [CUTOFF]
    assert result["generated_at"] == CUTOFF.isoformat() + "Z"
    assert result["catalog_count"] == 4
    assert result["coverage"] == [ancient.isoformat() + "Z", CUTOFF.isoformat() + "Z"]
    assert result["recent_counts"] == {"1": 1, "7": 2, "30": 2, "365": 2}
    assert [row["id"] for row in result["events"]] == [
        "synthetic-location-" + key for key in ("cutoff", "recent", "reference", "ancient")
    ]
    assert [row["id"] for row in result["nearest"]] == [
        "synthetic-location-" + key for key in ("ancient", "reference", "recent", "cutoff")
    ]
    assert result["largest"]["id"] == "synthetic-location-ancient"
    assert sum(row["count"] for row in result["magnitude_distribution"]) == 4
    assert result["monthly"] == [
        {"date": reference.strftime("%Y-%m"), "count": 1},
        {"date": CUTOFF.strftime("%Y-%m"), "count": 2},
    ]
    assert result["historical_expected_30d"] == pytest.approx(30 / (365 * 10 - 30))
    assert result["recent_rate_ratio"] == pytest.approx(2 / result["historical_expected_30d"])
    assert result["forecast"]["available"] is False
    assert "Cell probabilities are not added" in result["forecast"]["reason"]
    assert any("publication-time completeness unknown" in text for text in result["limitations"])
    with catalog() as db:
        assert db.scalar(select(func.count()).select_from(EarthquakeEvent)) == 7


def test_nearby_endpoint_inherits_observation_cutoff(catalog, monkeypatch):
    from seismoai import api

    monkeypatch.setattr(api, "utcnow", lambda: CUTOFF)
    add(
        catalog,
        event("nearby-cutoff", CUTOFF),
        event("nearby-recent", CUTOFF - timedelta(days=1)),
        event("nearby-old", CUTOFF - timedelta(days=31)),
        event("nearby-future", CUTOFF + timedelta(microseconds=1)),
    )
    result = api.nearby(latitude=0, longitude=0, radius_km=100, days=30)
    assert [row["id"] for row in result["items"]] == [
        "synthetic-location-nearby-cutoff",
        "synthetic-location-nearby-recent",
    ]
    assert result["total"] == 2


@pytest.mark.parametrize("future", [True, False])
def test_candidate_cap_applies_to_observed_origins(catalog, future):
    at = CUTOFF + timedelta(microseconds=1) if future else CUTOFF - timedelta(days=1)
    with catalog.begin() as db:
        for start in range(0, 50001, 1000):
            db.execute(
                insert(EarthquakeEvent),
                [event(f"candidate-{i}", at) for i in range(start, min(start + 1000, 50001))],
            )
    if future:
        add(catalog, event("observed", CUTOFF))
        result = location.analyze(0, 0, 100)
        assert result["catalog_count"] == 1
        assert [row["id"] for row in result["events"]] == ["synthetic-location-observed"]
        with catalog() as db:
            assert db.scalar(select(func.count()).select_from(EarthquakeEvent)) == 50002
    else:
        with pytest.raises(ValueError, match="exceeds 50,000 candidates"):
            location.analyze(0, 0, 100)


@pytest.mark.parametrize("latitude,longitude", [(0, 179.9), (0, -179.9), (89.8, 179.9), (-89.8, -179.9)])
def test_wgs84_radius_preserves_dateline_and_polar_observations(catalog, latitude, longitude):
    inside = Geodesic.WGS84.Direct(latitude, longitude, 45, 49000)
    outside = Geodesic.WGS84.Direct(latitude, longitude, 45, 51000)
    add(
        catalog,
        event("center", CUTOFF, latitude, longitude),
        event("inside", CUTOFF - timedelta(days=1), inside["lat2"], inside["lon2"]),
        event("outside", CUTOFF - timedelta(days=1), outside["lat2"], outside["lon2"]),
        event("future-center", CUTOFF + timedelta(microseconds=1), latitude, longitude),
    )
    result = location.analyze(latitude, longitude, 50)
    assert {row["id"] for row in result["events"]} == {
        "synthetic-location-center",
        "synthetic-location-inside",
    }
    distances = {row["id"]: row["distance_km"] for row in result["events"]}
    assert distances["synthetic-location-center"] == pytest.approx(0, abs=1e-9)
    assert distances["synthetic-location-inside"] == pytest.approx(49, abs=1e-8)
