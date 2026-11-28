"""Observed seismicity around a real coordinate; occurrence is not ground shaking."""

import json
import math
from datetime import timedelta

import numpy as np
from sqlalchemy import or_, select

from .config import ROOT, utcnow
from .db import EarthquakeEvent, session
from .science import haversine


def analyze(latitude, longitude, radius_km):
    now = utcnow()
    delta = radius_km / 110
    angle = radius_km / 6335.0
    longitude_delta = (
        180
        if abs(latitude) + math.degrees(angle) >= 90
        else math.degrees(math.asin(min(1, math.sin(angle) / math.cos(math.radians(latitude)))))
    )
    west, east = longitude - longitude_delta, longitude + longitude_delta
    longitude_filter = EarthquakeEvent.longitude.between(west, east)
    if longitude_delta >= 180:
        longitude_filter = EarthquakeEvent.longitude.between(-180, 180)
    elif west < -180:
        longitude_filter = or_(EarthquakeEvent.longitude >= west + 360, EarthquakeEvent.longitude <= east)
    elif east > 180:
        longitude_filter = or_(EarthquakeEvent.longitude >= west, EarthquakeEvent.longitude <= east - 360)
    with session() as db:
        rows = db.scalars(
            select(EarthquakeEvent)
            .where(
                longitude_filter,
                EarthquakeEvent.latitude.between(latitude - delta, latitude + delta),
                EarthquakeEvent.event_type == "earthquake",
                EarthquakeEvent.time <= now,
            )
            .order_by(EarthquakeEvent.time.desc())
            .limit(50001)
        ).all()
    if len(rows) > 50000:
        raise ValueError("Radius query exceeds 50,000 candidates. Reduce the radius.")
    nearby = [
        (
            event,
            __import__("geographiclib.geodesic", fromlist=["Geodesic"]).Geodesic.WGS84.Inverse(
                latitude, longitude, event.latitude, event.longitude
            )["s12"]
            / 1000,
        )
        for event in rows
    ]
    nearby = [(event, distance) for event, distance in nearby if distance <= radius_km]
    from .api import event_json

    def render(pair):
        return event_json(pair[0]) | {"distance_km": pair[1]}

    earliest = min((e.time for e, _ in nearby), default=None)
    latest = max((e.time for e, _ in nearby), default=None)
    largest = max(nearby, key=lambda p: p[0].magnitude if p[0].magnitude is not None else -99, default=None)
    counts = {
        str(days): sum(
            e.time >= now - timedelta(days=days) and e.magnitude is not None and e.magnitude >= 4.5
            for e, _ in nearby
        )
        for days in (1, 7, 30, 365)
    }
    reference_end = now - timedelta(days=30)
    reference_start = max(earliest or now, now - timedelta(days=365 * 10))
    reference_days = max(0, (reference_end - reference_start).total_seconds() / 86400)
    reference_count = sum(
        reference_start <= e.time < reference_end and e.magnitude is not None and e.magnitude >= 4.5
        for e, _ in nearby
    )
    expected_30 = reference_count / reference_days * 30 if reference_days >= 365 else None
    magnitude = np.array([e.magnitude for e, _ in nearby if e.magnitude is not None])
    histogram = [
        {"minimum_magnitude": float(m), "count": int(((magnitude >= m) & (magnitude < m + 0.5)).sum())}
        for m in np.arange(2.5, 9.5, 0.5)
    ]
    monthly = {}
    for event, _ in nearby:
        if event.time >= now - timedelta(days=365 * 10):
            key = event.time.strftime("%Y-%m")
            monthly[key] = monthly.get(key, 0) + 1
    station_path = ROOT / "data/processed/stations.geojson"
    stations = []
    if station_path.exists():
        for f in json.loads(station_path.read_text()).get("features", []):
            lon, lat = f["geometry"]["coordinates"][:2]
            distance = float(haversine(latitude, longitude, lat, lon))
            if distance <= radius_km:
                stations.append(
                    f["properties"] | {"latitude": lat, "longitude": lon, "distance_km": distance}
                )
    return {
        "location": {"latitude": latitude, "longitude": longitude, "radius_km": radius_km},
        "generated_at": now.isoformat() + "Z",
        "catalog_count": len(nearby),
        "coverage": [
            earliest.isoformat() + "Z" if earliest else None,
            latest.isoformat() + "Z" if latest else None,
        ],
        "recent_counts": counts,
        "comparison_minimum_magnitude": 4.5,
        "largest": render(largest) if largest else None,
        "events": [render(pair) for pair in nearby[:100]],
        "events_limit": 100,
        "nearest": [render(pair) for pair in sorted(nearby, key=lambda p: p[1])[:10]],
        "stations": sorted(stations, key=lambda s: s["distance_km"]),
        "magnitude_distribution": histogram,
        "monthly": [{"date": key, "count": value} for key, value in sorted(monthly.items())],
        "historical_expected_30d": expected_30,
        "recent_rate_ratio": counts["30"] / expected_30 if expected_30 else None,
        "reference_period": [str(reference_start), str(reference_end)],
        "faults": {
            "available": False,
            "reason": "Use Global Fault Explorer for separately attributed mapped traces and distance analysis",
        },
        "forecast": {
            "available": False,
            "reason": "No validated joint radius forecast. Cell probabilities are not added.",
        },
        "limitations": [
            "Counts describe acquired USGS records: global M4.5+ historical / M2.5+ recent and more detailed Philippine M4+ records; coverage is unequal",
            "Earlier sparse coverage and mixed magnitude scales limit historical comparisons",
            "Station epochs may be historical or inactive; not a live network status",
            "Event distance uses the WGS84 ellipsoid; not a shaking estimate. Station distances use mean-radius great-circle geometry",
            "Catalog origin times and revisions are retrospective; publication-time completeness unknown",
        ],
    }
