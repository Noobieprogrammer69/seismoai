"""Overview filter metadata is verified against isolated synthetic SQL catalogs."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, func, insert, select
from sqlalchemy.orm import sessionmaker

from seismoai import intelligence
from seismoai.db import EarthquakeEvent

CUTOFF = datetime(2026, 6, 15, 12)


@pytest.fixture
def catalog(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'overview.sqlite3'}")
    EarthquakeEvent.__table__.create(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(intelligence, "session", factory)
    monkeypatch.setattr(intelligence, "utcnow", lambda: CUTOFF)
    rows = []

    def row(identifier, magnitude, at, event_type="earthquake"):
        return {
            "id": "synthetic-overview-" + identifier,
            "time": at,
            "updated": at,
            "first_seen": at,
            "latitude": 7,
            "longitude": 125,
            "depth": 10,
            "magnitude": magnitude,
            "event_type": event_type,
            "source": "SYNTHETIC TEST ONLY",
            "raw_hash": "synthetic-overview-" + identifier,
        }

    for period, days in (("recent", 1), ("reference", 8)):
        for name, magnitude in (
            ("below-regional", 3.999999),
            ("regional-boundary", 4.0),
            ("below-wide", 4.499999),
            ("wide-boundary", 4.5),
        ):
            rows.append(row(f"{period}-{name}", magnitude, CUTOFF - timedelta(days=days)))
    rows.extend(
        [
            row("future", 9, CUTOFF + timedelta(microseconds=1)),
            row("at-now", 9, CUTOFF),
            row("before-reference", 9, CUTOFF - timedelta(days=372)),
            row("non-earthquake", 9, CUTOFF - timedelta(days=1), "quarry blast"),
            row("unknown-magnitude", None, CUTOFF - timedelta(days=1)),
        ]
    )
    with factory.begin() as db:
        db.execute(insert(EarthquakeEvent), rows)
    yield factory
    engine.dispose()


@pytest.mark.parametrize(
    "bounds,minimum,count,names",
    [
        ((116, 4, 128, 22), 4.0, 3, {"regional-boundary", "below-wide", "wide-boundary"}),
        ((-180, -90, 180, 90), 4.5, 1, {"wide-boundary"}),
        ((110, 0, 140, 30), 4.0, 3, {"regional-boundary", "below-wide", "wide-boundary"}),
        ((110, 0, 140.000001, 30), 4.5, 1, {"wide-boundary"}),
        ((110, 0, 140, 30.000001), 4.5, 1, {"wide-boundary"}),
    ],
    ids=["regional", "global", "exact-30-degrees", "wide-longitude", "wide-latitude"],
)
def test_overview_reports_actual_sql_magnitude_filter(catalog, bounds, minimum, count, names):
    result = intelligence.overview(bounds, days=7)

    assert result["bounds"] == bounds
    assert result["count"] == count
    assert result["reference_count"] == count
    assert result["historical_expected"] == pytest.approx(count / 364 * 7)
    expected_ids = {"synthetic-overview-recent-" + name for name in names}
    assert {event["id"] for event in result["recent"]} == expected_ids
    assert {event["id"] for event in result["map_events"]} == expected_ids
    assert sum(day["count"] for day in result["timeline"]) == count
    with catalog() as db:
        assert db.scalar(select(func.count()).select_from(EarthquakeEvent)) == 13
    assert result["minimum_magnitude"] == minimum
