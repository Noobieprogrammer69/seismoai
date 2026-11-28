"""Coordinate-based observations and geological context, independent of photographic coverage."""

import math
import threading
from datetime import timedelta
from functools import lru_cache

import numpy as np
from shapely.geometry import Point, shape
from sqlalchemy import select

from .config import utcnow
from .db import EarthquakeEvent, Forecast, digest_json, session
from .geography import context, longitude_condition
from .geology import G, layer, lines, nearest_on_segments

LOCK = threading.Lock()


def direction(bearing):
    return ["north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"][
        int((bearing + 22.5) % 360 // 45)
    ]


@lru_cache(maxsize=1)
def boundary_parts():
    result = []
    for feature in layer("plate-boundaries")["features"]:
        for points in lines(feature["geometry"]):
            for a, b in zip(points, points[1:]):
                curve = G.InverseLine(a[1], a[0], b[1], b[0])
                mid = curve.Position(curve.s13 / 2)
                result.append((curve, mid["lat2"], mid["lon2"]))
    return result


def archived_cell(latitude, longitude):
    with session() as db:
        row = db.scalars(select(Forecast).order_by(Forecast.issued_at.desc()).limit(1)).first()
    if not row:
        return {"available": False, "reason": "No archived experimental forecast"}
    payload = row.payload
    if digest_json({k: v for k, v in payload.items() if k != "sha256"}) != row.digest:
        return {
            "available": False,
            "reason": "Archived forecast failed its content hash; no probability is displayed",
        }
    cell = next(
        (
            v
            for v in payload.get("cells", [])
            if v["bounds"][0] <= longitude < v["bounds"][2] and v["bounds"][1] <= latitude < v["bounds"][3]
        ),
        None,
    )
    if not cell:
        return {
            "available": False,
            "reason": "Outside the evaluated Philippine research grid. Global monitoring is not global forecasting evidence.",
        }
    expired = row.expires_at <= utcnow()
    return {
        "available": not expired,
        "reason": "Archived cell expired; inspect its history, not a current probability"
        if expired
        else None,
        "scope": "Entire archived geographic cell, NOT this street, building or requested radius",
        "cell": cell,
        "forecast_id": row.id,
        "issued_at": payload.get("issued_at"),
        "expires_at": payload.get("expires_at"),
        "input_cutoff": payload.get("input_cutoff"),
        "model_version": payload.get("model_version"),
        "magnitude_threshold": payload.get("magnitude_threshold"),
        "horizon_days": payload.get("horizon_days"),
        "validation": "Previously inspected regional historical evaluation; no demonstrated prospective skill",
        "limitations": "No validated joint radius/street forecast. Cell probabilities are never summed. No new inference or training is performed by this profile.",
    }


def profile(latitude, longitude, radius_km=50, days=3650, minimum=4.5, inventory="global"):
    # Ten-minute time bucket bounds cache growth; all geographic/analysis settings form the key.
    with LOCK:
        return _profile(
            latitude, longitude, radius_km, days, minimum, inventory, int(utcnow().timestamp() // 600)
        )


@lru_cache(maxsize=48)
def _profile(latitude, longitude, radius_km, days, minimum, inventory, bucket):
    from .api import event_json

    now = utcnow()
    start = now - timedelta(days=days)
    delta = radius_km / 110
    angle = radius_km / 6335
    lon_delta = (
        180
        if abs(latitude) + math.degrees(angle) >= 90
        else math.degrees(math.asin(min(1, math.sin(angle) / math.cos(math.radians(latitude)))))
    )
    west, east = longitude - lon_delta, longitude + lon_delta
    if lon_delta >= 180:
        west, east = -180, 180
    else:
        west, east = (west + 180) % 360 - 180, (east + 180) % 360 - 180
    with session() as db:
        candidates = db.scalars(
            select(EarthquakeEvent)
            .where(
                longitude_condition(west, east),
                EarthquakeEvent.latitude.between(max(-90, latitude - delta), min(90, latitude + delta)),
                EarthquakeEvent.time >= start,
                EarthquakeEvent.time <= now,
                EarthquakeEvent.magnitude >= minimum,
                EarthquakeEvent.event_type == "earthquake",
            )
            .order_by(EarthquakeEvent.time.desc())
            .limit(10001)
        ).all()
    truncated = len(candidates) > 10000
    observations = []
    for event in candidates[:10000]:
        distance = G.Inverse(latitude, longitude, event.latitude, event.longitude)
        if distance["s12"] <= radius_km * 1000:
            observations.append(
                event_json(event)
                | {
                    "epicentral_distance_km": distance["s12"] / 1000,
                    "bearing": distance["azi1"] % 360,
                    "direction": direction(distance["azi1"]),
                }
            )
    largest = max(observations, key=lambda v: v["magnitude"], default=None)
    recent_count = sum(v["time"] >= (now - timedelta(days=30)).isoformat() + "Z" for v in observations)
    reference_days = days - 30
    prior = len(observations) - recent_count
    expected = prior / reference_days * 30 if reference_days >= 365 and not truncated else None
    from .geology import proximity as local_proximity
    from .global_geology import proximity as global_proximity

    faults = (local_proximity if inventory == "philippines" else global_proximity)(latitude, longitude, 3)
    for fault in faults["items"]:
        point = fault["nearest_point"]
        bearing = G.Inverse(latitude, longitude, point[1], point[0])["azi1"] % 360
        fault["bearing"] = bearing
        fault["direction"] = direction(bearing)
    point = Point(longitude, latitude)
    plates = [
        {"name": f["properties"].get("PlateName"), "code": f["properties"].get("Code")}
        for f in context("plates")["features"]
        if shape(f["geometry"]).covers(point)
    ]
    parts = boundary_parts()
    boundary = None
    if parts:
        distance, nearest = nearest_on_segments(latitude, longitude, parts)
        boundary = {
            "distance_km": distance,
            "nearest_point": nearest,
            "source": "Bird PB2002 / Nordpil-Ahlenius",
            "meaning": "Nearest point on the acquired plate-boundary model; not a local fault or trench surface",
        }
    mag = np.array([v["magnitude"] for v in observations])
    depths = [v["depth"] for v in observations if v["depth"] is not None]
    geometry = list(faults["measurement"]["features"])
    from .global_geology import split_display

    for feature in geometry:
        feature["geometry"] = split_display(feature["geometry"])
    ring = []
    for azimuth in range(0, 361, 5):
        p = G.Direct(latitude, longitude, azimuth, radius_km * 1000)
        ring.append([p["lon2"], p["lat2"]])
    geometry.append(
        {
            "type": "Feature",
            "geometry": split_display({"type": "LineString", "coordinates": ring}),
            "properties": {"meaning": "Geographic analysis radius only; not a hazard boundary or safe zone"},
        }
    )
    for v in observations[:100]:
        geometry.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [v["longitude"], v["latitude"]]},
                "properties": {
                    "id": v["id"],
                    "magnitude": v["magnitude"],
                    "meaning": "Recorded earthquake epicenter",
                },
            }
        )
    if faults["items"]:
        geometry.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": faults["items"][0]["nearest_point"]},
                "properties": {"meaning": "Calculated nearest point on acquired mapped fault trace"},
            }
        )
    geometry.append(
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [longitude, latitude]},
            "properties": {"meaning": "Current scientific analysis coordinate"},
        }
    )
    fingerprint = digest_json(
        {
            "observations": [(v["id"], v["updated"]) for v in observations],
            "query": [latitude, longitude, radius_km, days, minimum, inventory],
            "geology": [(v["id"], v["distance_km"]) for v in faults["items"]],
        }
    )
    return {
        "query": {
            "latitude": latitude,
            "longitude": longitude,
            "radius_km": radius_km,
            "minimum_magnitude": minimum,
            "start": start.isoformat() + "Z",
            "end": now.isoformat() + "Z",
            "days": days,
            "fault_inventory": inventory,
        },
        "generated_at": now.isoformat() + "Z",
        "data_hash": fingerprint,
        "count": len(observations),
        "candidate_limit_reached": truncated,
        "events": observations[:100],
        "events_limit": 100,
        "largest": largest,
        "latest": observations[0] if observations else None,
        "recent_30d_count": recent_count,
        "historical_expected_30d": expected,
        "recorded_rate_ratio": recent_count / expected if expected else None,
        "comparison_reference_days": reference_days if expected is not None else None,
        "magnitude_distribution": [
            {"minimum": float(m), "count": int(((mag >= m) & (mag < m + 0.5)).sum())}
            for m in np.arange(minimum, 10, 0.5)
        ],
        "depth_distribution": {
            "shallow_0_70_km": sum(0 <= d < 70 for d in depths),
            "intermediate_70_300_km": sum(70 <= d < 300 for d in depths),
            "deep_300_plus_km": sum(d >= 300 for d in depths),
            "other_or_missing": len(observations) - sum(d >= 0 for d in depths),
        },
        "faults": faults,
        "plates": plates,
        "plate_boundary": boundary,
        "geometry": {"type": "FeatureCollection", "features": geometry},
        "forecast": archived_cell(latitude, longitude),
        "elevation": {"available": False, "reason": "No verified elevation sample acquired"},
        "hazard": {
            "available": False,
            "reason": "No licensed, validated site-specific hazard/GMPE/soil/Vs30 dataset integrated. No hazard value is inferred from a photo or fault distance.",
        },
        "sources": [
            {"name": "USGS acquired catalog", "url": "https://earthquake.usgs.gov/fdsnws/event/1/"},
            {
                "name": "GEM mapped surface traces, CC BY-SA 4.0",
                "url": "https://github.com/GEMScienceTools/gem-global-active-faults",
            },
            {"name": "Bird PB2002 plate model", "url": "https://doi.org/10.1029/2001GC000252"},
        ],
        "limitations": [
            "Acquired observations have unequal geographic, magnitude and historical coverage. The query interval is not a completeness claim.",
            "Recent-versus-historical counts are descriptive; reporting changes and mixed magnitude scales can affect comparisons.",
            "Distances are WGS84 epicentral surface distances, not hypocentral distance, shaking, safety zones or causative fault associations.",
            "Nearest mapped trace does not imply a complete fault inventory. Missing geometry is not evidence that faults are absent. Original traces are used for distance; optional EFSM20 modeled edges are excluded.",
            "Street photographs are dated observations with positioning uncertainty. No damage, structural safety, ground motion or future earthquake is inferred from their appearance.",
            "The radius and minimum magnitude must be interpreted together with the displayed time interval. Forecast cells have a separate explicit geography and definition.",
        ],
    }


def explain(question, data, bearing=None):
    text = question.casefold()
    q = data["query"]
    if any(word in text for word in ("safe", "damage", "collapse", "imminent", "predict exactly")):
        paragraphs = [
            "Street photographs, fault distance and these occurrence models cannot establish building safety or an imminent earthquake. No structural assessment or exact earthquake prediction is provided."
        ]
    elif "fault" in text:
        f = data["faults"]["items"]
        paragraphs = [
            f"The nearest acquired mapped trace is {f[0]['name']}, {f[0]['distance_km']:.2f} km {f[0]['direction']} of the analysis coordinate. This is the shortest WGS84 distance to its actual mapped line, not to an arbitrary fault marker."
            if f
            else "Mapped fault context is unavailable; absence of faults is not inferred.",
            data["faults"]["limitations"],
        ]
    elif any(word in text for word in ("forecast", "probability", "reliable")):
        forecast = data["forecast"]
        paragraphs = [
            forecast.get("reason")
            or "An archived experimental forecast cell covers this coordinate. Inspect its whole cell bounds, threshold, validity and model evaluation. It is not a street or building forecast.",
            "Cell probabilities are not added into a radius probability. Historical evaluation does not establish prospective skill or structural safety.",
        ]
    elif "depth" in text:
        paragraphs = [
            "Depth is the reported distance below Earth's surface to an earthquake's origin. Epicentral distance on this map is a surface distance and does not include depth. Shaking also depends on rupture, propagation and local conditions.",
            f"Within this filtered query, recorded depth categories are {data['depth_distribution']}. They are observations, not an underground geological survey.",
        ]
    elif "plate" in text or "why" in text:
        paragraphs = [
            f"The acquired PB2002 model assigns this point to: {', '.join(p['name'] for p in data['plates']) or 'no resolved plate polygon'}. Plate interactions help explain broad seismicity patterns; this context does not identify a causative fault for any event."
        ]
    elif "hazard" in text or "shaking" in text:
        paragraphs = [
            data["hazard"]["reason"],
            "Long-term ground-motion hazard, recorded shaking and short-term earthquake occurrence are different quantities. No arbitrary combined risk score is calculated.",
        ]
    else:
        paragraphs = [
            f"The acquired catalog contains {data['count']} qualifying records within {q['radius_km']} km at M{q['minimum_magnitude']}+ from {q['start']} to {q['end']}. Recent 30-day count: {data['recent_30d_count']}. Coverage is unequal; low counts do not establish safety."
        ]
    return {
        "paragraphs": paragraphs,
        "query": q,
        "data_hash": data["data_hash"],
        "viewing_bearing": bearing,
        "sources": data["sources"],
        "limitations": data["limitations"],
        "method": "Validated coordinate/radius query, WGS84 geometry and structured scientific templates; no paid LLM or arbitrary SQL",
    }
