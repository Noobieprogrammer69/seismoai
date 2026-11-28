"""Global bounds, country context, geodesic sections and diagnostic catalog quality."""

import json
import math
from functools import lru_cache

import numpy as np
from shapely.geometry import Point, shape
from sqlalchemy import or_, select

from .config import ROOT, utcnow
from .db import EarthquakeEvent, session
from .geology import G
from .science import b_value, completeness


def longitude_condition(west, east):
    if west == -180 and east == 180:
        return EarthquakeEvent.longitude.between(-180, 180)
    if west < east:
        return EarthquakeEvent.longitude.between(west, east)
    return or_(EarthquakeEvent.longitude >= west, EarthquakeEvent.longitude <= east)


def bounds_conditions(bounds):
    w, s, e, n = bounds
    if s >= n or w == e:
        raise ValueError("Invalid geographic bounds")
    return [
        longitude_condition(w, e),
        EarthquakeEvent.latitude.between(s, n),
        EarthquakeEvent.event_type == "earthquake",
    ]


@lru_cache(maxsize=4)
def context(name):
    import hashlib

    key = {"countries": "global-countries", "plates": "plate-polygons"}[name]
    path = ROOT / f"data/manifests/{key}.json"
    if not path.exists():
        return {"type": "FeatureCollection", "features": [], "available": False}
    meta = json.loads(path.read_text())
    source = ROOT / meta["processed_path"]
    if not source.exists() or hashlib.sha256(source.read_bytes()).hexdigest() != meta["processed_sha256"]:
        return {
            "type": "FeatureCollection",
            "features": [],
            "available": False,
            "metadata": meta,
            "reason": "Geographic data missing or checksum failed. Run make global-layers; preserve corrupt inputs.",
        }
    return json.loads(source.read_text()) | {"metadata": meta, "available": True}


def rows_in(bounds, start=None, end=None, minimum=0, limit=50000):
    conditions = bounds_conditions(bounds) + [EarthquakeEvent.magnitude >= minimum]
    if start is not None:
        conditions.append(EarthquakeEvent.time >= start)
    if end is not None:
        conditions.append(EarthquakeEvent.time < end)
    with session() as db:
        rows = db.scalars(
            select(EarthquakeEvent).where(*conditions).order_by(EarthquakeEvent.time.desc()).limit(limit + 1)
        ).all()
    return rows[:limit], len(rows) > limit


def quality(bounds, days=365):
    from datetime import timedelta

    rows, truncated = rows_in(bounds, utcnow() - timedelta(days=days), limit=30000)
    mags = np.asarray([r.magnitude for r in rows if r.magnitude is not None])
    mc = completeness(mags)
    scales = {}
    missing = {"depth": 0, "horizontal_uncertainty": 0, "depth_uncertainty": 0}
    delays = []
    cells = {}
    years = {}
    for r in rows:
        scales[r.magnitude_type or "unreported"] = scales.get(r.magnitude_type or "unreported", 0) + 1
        missing["depth"] += int(r.depth is None)
        missing["horizontal_uncertainty"] += int(r.quality.get("horizontalError") is None)
        missing["depth_uncertainty"] += int(r.quality.get("depthError") is None)
        if r.first_seen and r.time and r.time > utcnow() - timedelta(days=31):
            delays.append(max(0, (r.first_seen - r.time).total_seconds() / 3600))
        key = (min(17, math.floor((r.latitude + 90) / 10)), min(35, math.floor((r.longitude + 180) / 10)))
        cells.setdefault(key, []).append(r.magnitude)
        years.setdefault(str(r.time.year), []).append(r.magnitude)
    features = []
    for (i, j), values in cells.items():
        w, s = j * 10 - 180, i * 10 - 90
        estimate = completeness(values)
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "count": len(values),
                    "mc_maxc": estimate,
                    "support": "descriptive_only" if estimate is not None else "insufficient_sample",
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[w, s], [w + 10, s], [w + 10, s + 10], [w, s + 10], [w, s]]],
                },
            }
        )
    return {
        "records": len(rows),
        "truncated": truncated,
        "days": days,
        "magnitude_types": scales,
        "missing": missing,
        "mc_maxc": mc,
        "b_value": b_value(mags, mc) if mc is not None else None,
        "periods": [
            {"year": year, "records": len(values), "mc_maxc": completeness(values)}
            for year, values in sorted(years.items())
        ],
        "first_seen_delay_hours": {
            "n": len(delays),
            "median": float(np.median(delays)) if delays else None,
            "p95": float(np.percentile(delays, 95)) if delays else None,
            "meaning": "First acquired by SeismoAI, NOT provider publication latency; historical backfills inflate this diagnostic.",
        },
        "cells": {"type": "FeatureCollection", "features": features},
        "forecast_support": {
            "status": "insufficient_forecast_evidence",
            "reason": "MAXC and sample size do not establish completeness. Mixed scales, thresholded acquisition and publication-time gaps require independent regional evaluation.",
        },
        "limitations": [
            "MAXC is descriptive and biased by download truncation; no completeness certification.",
            "Global M4.5 history and M2.5 recent feed have different acquisition floors.",
            "Source revisions are preserved; network changes, deleted events and catalog gaps are not fully reconstructed.",
            "Quality map shows sampled counts / MAXC, not shaking hazard or forecast skill.",
        ],
    }


def camera_bounds(geometry):
    from shapely import get_coordinates

    coordinates = get_coordinates(shape(geometry))
    longitudes = np.unique(np.mod(coordinates[:, 0], 360))
    if not len(longitudes):
        raise ValueError("Empty geographic geometry")
    gaps = np.diff(np.r_[longitudes, longitudes[0] + 360])
    gap = int(np.argmax(gaps))
    west = float(longitudes[(gap + 1) % len(longitudes)])
    span = float(360 - gaps[gap])
    west = (west + 180) % 360 - 180
    south, north = float(coordinates[:, 1].min()), float(coordinates[:, 1].max())
    if south <= -89 or north >= 89:
        return [-180, south, 180, north]
    return [west, south, west + span, north]


def country(code, days=30):
    from datetime import timedelta

    from .api import event_json

    feature = next((f for f in context("countries")["features"] if f["id"] == code), None)
    if feature is None:
        raise ValueError("Country not in acquired Natural Earth inventory")
    polygon = shape(feature["geometry"])
    bounds = polygon.bounds
    rows, truncated = rows_in(bounds, minimum=0, limit=50000)
    selected = [r for r in rows if polygon.covers(Point(r.longitude, r.latitude))]
    recent = [r for r in selected if r.time >= utcnow() - timedelta(days=days)]
    largest = max(selected, key=lambda r: r.magnitude or -99, default=None)
    plates = [
        {"code": f["properties"]["Code"], "name": f["properties"]["PlateName"]}
        for f in context("plates")["features"]
        if shape(f["geometry"]).intersects(polygon)
    ]
    from .global_geology import global_layer, index

    traces, tree, _, _ = index()
    fault_count = sum(
        traces[int(i)]["properties"]["structure_class"] == "fault_or_unclassified"
        for i in tree.query(polygon, predicate="intersects")
    )
    if not global_layer().get("available"):
        fault_count = None
    from .fault_coverage import country_support

    support = country_support(code)
    return {
        "country": feature,
        "camera_bounds": camera_bounds(feature["geometry"]),
        "days": days,
        "recorded_count": len(selected),
        "recent_count": len(recent),
        "candidate_limit_reached": truncated,
        "largest": event_json(largest) if largest else None,
        "events": [event_json(r) for r in recent[:500]],
        "coverage": [
            min((r.time for r in selected), default=utcnow()).isoformat() + "Z",
            max((r.time for r in selected), default=utcnow()).isoformat() + "Z",
        ]
        if selected
        else [],
        "magnitude_distribution": [
            {"minimum": m, "count": sum(m <= r.magnitude < m + 1 for r in selected)} for m in range(2, 10)
        ],
        "depth_distribution": {
            "shallow": sum(r.depth is not None and r.depth < 70 for r in selected),
            "intermediate": sum(r.depth is not None and 70 <= r.depth < 300 for r in selected),
            "deep": sum(r.depth is not None and r.depth >= 300 for r in selected),
            "unknown": sum(r.depth is None for r in selected),
        },
        "plates": plates,
        "mapped_fault_segments": fault_count,
        "fault_inventory_support": support,
        "regional_fault_models": {
            "count": support.get("efsm20_source_models") if support else None,
            "meaning": "INGV EFSM20 modeled crustal source top-edge projections; not mapped surface fault traces or a complete national inventory.",
            "source_url": "https://seismofaults.eu/efsm20",
        },
        "forecast_status": "experimentally_evaluated_research_extent_only"
        if code == "PHL"
        else "insufficient_forecast_evidence",
        "forecast_note": "Philippine models cover a research rectangle, not a country-wide validated probability. No model transfer to other countries.",
        "monitoring_coverage": "acquired_records_only",
        "station_coverage": "Regional station epochs only; global network completeness not established",
        "limitations": [
            "Generalized Natural Earth land polygons exclude offshore EEZ and small islands; country counts are not shaking risk rankings.",
            "Earthquakes/faults may lie outside national boundaries and still affect a country.",
            "Thresholded, unequal historical coverage; countries cannot be compared by raw counts alone.",
        ],
    }


def geodesic_line(a, b, spacing_km=25):
    from .global_geology import split_display

    line = G.InverseLine(a[1], a[0], b[1], b[0])
    count = max(1, math.ceil(line.s13 / (spacing_km * 1000)))
    coordinates = []
    for i in range(count + 1):
        p = line.Position(line.s13 * i / count)
        coordinates.append([p["lon2"], p["lat2"]])
    return {
        "distance_km": line.s13 / 1000,
        "geometry": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"meaning": "WGS84 geodesic distance; not shaking hazard"},
                    "geometry": split_display({"type": "LineString", "coordinates": coordinates}),
                }
            ],
        },
    }


def cross_section(a, b, width_km, minimum=4.5, days=3650):
    from datetime import timedelta

    from scipy.optimize import minimize_scalar

    from .api import event_json

    line = G.InverseLine(a[1], a[0], b[1], b[0])
    length = line.s13 / 1000
    if not 1 <= length <= 5000:
        raise ValueError("Section length must be 1–5,000 km")
    midpoint = line.Position(line.s13 / 2)
    radius = length / 2 + width_km
    delta = min(180, radius / 110)
    angle = radius / 6335.0
    ld = (
        180
        if abs(midpoint["lat2"]) + math.degrees(angle) >= 90
        else math.degrees(math.asin(min(1, math.sin(angle) / math.cos(math.radians(midpoint["lat2"])))))
    )
    center = midpoint["lon2"]
    west = -180 if ld >= 180 else (center - ld + 180) % 360 - 180
    east = 180 if ld >= 180 else (center + ld + 180) % 360 - 180
    rows, truncated = rows_in(
        (west, max(-90, midpoint["lat2"] - delta), east, min(90, midpoint["lat2"] + delta)),
        utcnow() - timedelta(days=days),
        minimum=minimum,
        limit=5000,
    )
    result = []
    for r in rows:
        if r.depth is None:
            continue

        # Geodesic projection, including endpoint checks. Bounded candidate budget is disclosed.
        def dist(s):
            p = line.Position(float(s))
            return G.Inverse(r.latitude, r.longitude, p["lat2"], p["lon2"])["s12"]

        optimum = minimize_scalar(dist, bounds=(0, line.s13), method="bounded", options={"xatol": 1})
        along = min((0, line.s13, float(optimum.x)), key=dist)
        distance = dist(along) / 1000
        if distance <= width_km:
            result.append(event_json(r) | {"along_km": along / 1000, "cross_track_km": distance})
    return {
        "start": a,
        "end": b,
        "length_km": length,
        "corridor_half_width_km": width_km,
        "events": result,
        "candidate_limit_reached": truncated,
        "depth_scale": "Depth and horizontal distance in km; chart aspect ratio may differ, axes explicit",
        "geometry": geodesic_line(a, b)["geometry"],
        "limitations": "Observed hypocenters only, with source uncertainty. No measured fault planes or slab model are inferred. Latest 5,000 bounding candidates maximum.",
    }
