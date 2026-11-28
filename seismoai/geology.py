"""Licensed reference geology and WGS84 trace distances; never rupture attribution."""

import hashlib
import json
import math
from functools import lru_cache

from geographiclib.geodesic import Geodesic
from scipy.optimize import minimize_scalar
from shapely.geometry import LineString, mapping
from shapely.ops import transform

from .config import ROOT
from .fault_names import fault_identity

G = Geodesic.WGS84
LIMITATION = (
    "Distance to a mapped surface trace is not distance to a rupture at depth, a shaking estimate, "
    "or a safety classification. This incomplete reference-scale inventory has unquantified mapping "
    "uncertainty. A nearby earthquake is not necessarily associated with this fault."
)


def lines(geometry):
    return [geometry["coordinates"]] if geometry["type"] == "LineString" else geometry["coordinates"]


def movement_class(slip):
    value = str(slip or "").strip().lower().replace("_", "-")
    if value in {"strike-slip", "dextral", "sinistral", "dextral-transform", "sinistral-transform"}:
        return "strike-slip"
    if value == "normal":
        return "normal"
    if value in {"reverse", "blind thrust", "blind-thrust", "subduction-thrust"}:
        return "reverse"
    if "oblique" in value or (
        ("normal" in value or "reverse" in value)
        and any(v in value for v in ("dextral", "sinistral", "strike-slip"))
    ):
        return "oblique"
    return "unspecified"


def structure_class(slip):
    value = str(slip or "").strip().lower()
    return (
        "fold"
        if value in {"anticline", "syncline"}
        else "ridge"
        if value == "spreading_ridge"
        else "fault_or_unclassified"
    )


@lru_cache(maxsize=2)
def layer(name):
    manifest_path = ROOT / f"data/manifests/{name}.json"
    if not manifest_path.exists():
        return {
            "type": "FeatureCollection",
            "features": [],
            "available": False,
            "reason": "Run python scripts/acquire_geology.py to acquire licensed reference data.",
        }
    meta = json.loads(manifest_path.read_text())
    path = ROOT / meta["processed_path"]
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != meta["processed_sha256"]:
        return {
            "type": "FeatureCollection",
            "features": [],
            "available": False,
            "reason": "Reference geometry is missing or failed its checksum. Re-run acquisition.",
        }
    document = json.loads(path.read_text())
    for feature in document["features"]:
        p = feature["properties"]
        p["name"] = p.get("name") or p.get("Name") or "Unnamed mapped segment"
        coords = [c for line in lines(feature["geometry"]) for c in line]
        feature["bbox"] = [
            min(c[0] for c in coords),
            min(c[1] for c in coords),
            max(c[0] for c in coords),
            max(c[1] for c in coords),
        ]
        if name == "gem-faults":
            p.update(fault_identity(p, feature["id"]))
            p["mapped_length_km"] = (
                sum(
                    G.Inverse(a[1], a[0], b[1], b[0])["s12"]
                    for line in lines(feature["geometry"])
                    for a, b in zip(line, line[1:])
                )
                / 1000
            )
            p["movement_class"] = movement_class(p.get("slip_type"))
            p["activity"] = "Active-fault compilation; per-segment activity age not supplied"
    return document | {"metadata": meta, "available": True, "limitations": LIMITATION}


def fault(identifier):
    if identifier.startswith("g:"):
        from .global_geology import get_fault

        return get_fault(identifier)
    found = next((f for f in layer("gem-faults")["features"] if str(f["id"]) == identifier), None)
    if found is None:
        raise ValueError("Mapped fault segment not found")
    return found


@lru_cache(maxsize=512)
def segments(identifier):
    if identifier.startswith("g:"):
        from .global_geology import parts

        return parts(identifier)
    result = []
    for line in lines(fault(identifier)["geometry"]):
        for a, b in zip(line, line[1:]):
            geodesic = G.InverseLine(a[1], a[0], b[1], b[0])
            midpoint = geodesic.Position(geodesic.s13 / 2)
            result.append((geodesic, midpoint["lat2"], midpoint["lon2"]))
    return result


def nearest_on_segments(latitude, longitude, parts):
    best = (math.inf, None)
    candidates = sorted(
        (max(0, G.Inverse(latitude, longitude, lat, lon)["s12"] - line.s13 / 2), index)
        for index, (line, lat, lon) in enumerate(parts)
    )
    for lower, index in candidates:
        if lower > best[0]:
            break
        line = parts[index][0]

        def distance(metres):
            p = line.Position(float(metres))
            return G.Inverse(latitude, longitude, p["lat2"], p["lon2"])["s12"]

        optimum = minimize_scalar(
            distance, bounds=(0, max(0.00001, line.s13)), method="bounded", options={"xatol": 0.01}
        )
        for position in (0, line.s13, float(optimum.x)):
            dist = distance(position)
            if dist < best[0]:
                p = line.Position(position)
                best = (dist, [p["lon2"], p["lat2"]])
    return best[0] / 1000, best[1]


def proximity(latitude, longitude, limit=5):
    features = layer("gem-faults")["features"]
    # Triangle inequality provides a conservative lower bound; no planar distance is reported.
    candidates = []
    for f in features:
        parts = segments(str(f["id"]))
        lower = min(
            (
                max(0, G.Inverse(latitude, longitude, lat, lon)["s12"] - line.s13 / 2)
                for line, lat, lon in parts
            ),
            default=math.inf,
        )
        candidates.append((lower / 1000, f))
    ranked = []
    for lower, feature in sorted(candidates, key=lambda v: v[0]):
        if len(ranked) >= limit and lower > ranked[-1]["distance_km"]:
            break
        distance, point = nearest_on_segments(latitude, longitude, segments(str(feature["id"])))
        ranked.append(
            {
                "id": str(feature["id"]),
                "name": feature["properties"]["name"],
                "distance_km": distance,
                "nearest_point": point,
                "mapped_length_km": feature["properties"]["mapped_length_km"],
                "movement": feature["properties"].get("slip_type"),
            }
        )
        ranked.sort(key=lambda v: v["distance_km"])
        ranked = ranked[:limit]
    connection = []
    if ranked:
        connection = [
            {
                "type": "Feature",
                "properties": {"meaning": "Shortest WGS84 surface distance to mapped trace"},
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[longitude, latitude], ranked[0]["nearest_point"]],
                },
            }
        ]
    return {
        "items": ranked,
        "location": {"latitude": latitude, "longitude": longitude},
        "measurement": {"type": "FeatureCollection", "features": connection},
        "method": "WGS84 ellipsoidal geodesics; numeric minimum on every candidate trace segment (0.01 m optimization tolerance, not map accuracy)",
        "limitations": LIMITATION,
        "coverage": "GEM Philippines constituent only (116 mapped segments). A distant result does not establish absence of local faults.",
    }


@lru_cache(maxsize=64)
def band(identifier, distance_km):
    feature = fault(identifier)
    b = feature["bbox"]
    lat, lon = (b[1] + b[3]) / 2, (b[0] + b[2]) / 2
    if b[2] - b[0] > 15 or b[3] - b[1] > 15:
        raise ValueError("Trace exceeds local band projection budget; choose a shorter mapped segment")

    def forward(x, y, z=None):
        p = G.Inverse(lat, lon, y, x)
        angle = math.radians(p["azi1"])
        return p["s12"] * math.sin(angle), p["s12"] * math.cos(angle)

    def inverse(x, y, z=None):
        p = G.Direct(lat, lon, math.degrees(math.atan2(x, y)), math.hypot(x, y))
        return p["lon2"], p["lat2"]

    from shapely.ops import unary_union

    projected = []
    for line in lines(feature["geometry"]):
        dense = []
        for a, b in zip(line, line[1:]):
            geodesic = G.InverseLine(a[1], a[0], b[1], b[0])
            for step in range(max(1, math.ceil(geodesic.s13 / 2000))):
                p = geodesic.Position(step * min(2000, geodesic.s13))
                dense.append(forward(p["lon2"], p["lat2"]))
        dense.append(forward(*line[-1]))
        projected.append(LineString(dense).buffer(distance_km * 1000, quad_segs=24))
    geometry = transform(inverse, unary_union(projected))
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "distance_km": distance_km,
                    "meaning": "Approximate geographic proximity band; NOT an official hazard boundary or safety zone",
                    "method": "Local ellipsoidal azimuthal-equidistant projection, 2 km trace sampling, round buffer; projection and polygon approximation error increases away from center",
                    "license": "CC BY-SA 4.0; derived from GEM GAF-DB",
                },
                "geometry": mapping(geometry),
            }
        ],
        "limitations": LIMITATION,
    }


def fault_context(identifier):
    from datetime import timedelta

    from sqlalchemy import select

    from .api import event_json
    from .config import utcnow
    from .db import EarthquakeEvent, session

    f = fault(identifier)
    if identifier.startswith("g:"):
        f = dict(f, properties=dict(f["properties"]))
        f["properties"]["mapped_length_km"] = sum(line.s13 for line, _, _ in segments(identifier)) / 1000
    w, s, e, n = f["bbox"]
    # Longitude margins grow near the poles. Dateline traces retain a conservative global envelope.
    dlat = 25 / 110
    edge_lat = min(90, max(abs(s), abs(n)) + dlat)
    dlon = 180 if edge_lat >= 90 else min(180, dlat / max(0.0001, math.cos(math.radians(edge_lat))))
    if e - w + 2 * dlon >= 360:
        w, e = -180, 180
    else:
        w, e = (w - dlon + 180) % 360 - 180, (e + dlon + 180) % 360 - 180
    s, n = max(-90, s - dlat), min(90, n + dlat)
    with session() as db:
        candidates = db.scalars(
            select(EarthquakeEvent)
            .where(
                __import__("seismoai.geography", fromlist=["longitude_condition"]).longitude_condition(w, e),
                EarthquakeEvent.latitude.between(s, n),
                EarthquakeEvent.time >= utcnow() - timedelta(days=365),
                EarthquakeEvent.event_type == "earthquake",
            )
            .order_by(EarthquakeEvent.time.desc())
            .limit(1001)
        ).all()
    # Bounded exact distance checks; newest observations first. Report scope explicitly.
    events = []
    for event in candidates[:1000]:
        distance, _ = nearest_on_segments(event.latitude, event.longitude, segments(identifier))
        if distance <= 25:
            events.append(event_json(event) | {"trace_distance_km": distance})
    nearby_places = []
    place_path = ROOT / "data/processed/geology/reference-places.json"
    if place_path.exists():
        for place in json.loads(place_path.read_text()):
            if (
                (w <= place["longitude"] <= e)
                if w < e
                else (place["longitude"] >= w or place["longitude"] <= e)
            ) and s <= place["latitude"] <= n:
                distance, _ = nearest_on_segments(place["latitude"], place["longitude"], segments(identifier))
                if distance <= 25:
                    nearby_places.append(place | {"trace_distance_km": distance})
    nearby_places.sort(key=lambda p: p["trace_distance_km"])
    return {
        "feature": f,
        "nearby_places": nearby_places[:12],
        "place_source": "Natural Earth reference settlement coordinates, public domain; not a complete city or municipality inventory",
        "events": events[:50],
        "matched_count": len(events),
        "candidate_limit_reached": len(candidates) > 1000,
        "definition": "Cataloged events within 25 km of this trace in the past 365 days; at most 1,000 bounding-box candidates checked. Proximity does not identify the causative fault.",
        "metadata": __import__("seismoai.global_geology", fromlist=["global_layer"])
        .global_layer()
        .get("metadata")
        if identifier.startswith("g:")
        else layer("gem-faults").get("metadata"),
        "limitations": LIMITATION,
    }
