"""Global GEM source-preserving indexed reference queries; original traces for measurement."""

import hashlib
import json
from functools import lru_cache

import numpy as np
from shapely.geometry import box, shape
from shapely.strtree import STRtree

from .config import ROOT
from .fault_names import fault_identity
from .geology import LIMITATION, G, lines, movement_class, nearest_on_segments, structure_class


def ecef(lon, lat):
    lon, lat = np.radians(lon), np.radians(lat)
    a = 6378137.0
    e2 = 6.6943799901413165e-3
    n = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    return np.column_stack(
        (n * np.cos(lat) * np.cos(lon), n * np.cos(lat) * np.sin(lon), n * (1 - e2) * np.sin(lat))
    )


@lru_cache(maxsize=1)
def global_layer():
    path = ROOT / "data/manifests/global-faults.json"
    if not path.exists():
        return {
            "type": "FeatureCollection",
            "features": [],
            "available": False,
            "reason": "Global geology not acquired",
        }
    meta = json.loads(path.read_text())
    path = ROOT / meta["processed_path"]
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != meta["processed_sha256"]:
        return {
            "type": "FeatureCollection",
            "features": [],
            "available": False,
            "metadata": meta,
            "reason": "Global fault geometry missing or checksum failed. Run make global-layers; preserve damaged inputs for inspection.",
        }
    document = json.loads(path.read_text())
    for f in document["features"]:
        p = f["properties"]
        p.update(fault_identity(p, f["id"]))
        p["movement_class"] = movement_class(p.get("slip_type"))
        p["structure_class"] = structure_class(p.get("slip_type"))
    return document | {"available": True, "metadata": meta, "limitations": LIMITATION}


@lru_cache(maxsize=1)
def index():
    features = global_layer()["features"]
    geometries = [shape(f["geometry"]) for f in features]
    limits = []
    for f in features:
        parts = lines(f["geometry"])
        coords = np.asarray([p[:2] for line in parts for p in line])
        xyz = ecef(coords[:, 0], coords[:, 1])
        padding = 0
        for line in parts:
            points = np.asarray(line)
            delta = np.diff(points[:, :2], axis=0)
            delta[:, 0] = (delta[:, 0] + 180) % 360 - 180
            padding = max(
                padding, float(np.max(np.radians(np.abs(delta).sum(axis=1)) * 6500000 / 2, initial=0))
            )
        limits.append([*(xyz.min(axis=0) - padding), *(xyz.max(axis=0) + padding)])
    return (
        features,
        STRtree(geometries),
        np.asarray(limits),
        {str(f["id"]): i for i, f in enumerate(features)},
    )


def get_fault(identifier):
    features, _, _, ids = index()
    if identifier not in ids:
        raise ValueError("Global fault identifier not found")
    return features[ids[identifier]]


@lru_cache(maxsize=128)
def parts(identifier):
    result = []
    for line in lines(get_fault(identifier)["geometry"]):
        for a, b in zip(line, line[1:]):
            curve = G.InverseLine(a[1], a[0], b[1], b[0])
            m = curve.Position(curve.s13 / 2)
            result.append((curve, m["lat2"], m["lon2"]))
    return result


def split_display(geometry):
    """Split dateline crossings along the WGS84 geodesic; retain original for measurement."""
    output = []
    for points in lines(geometry):
        current = [points[0][:2]]
        for a, b in zip(points, points[1:]):
            if abs(b[0] - a[0]) <= 180:
                current.append(b[:2])
                continue
            curve = G.InverseLine(a[1], a[0], b[1], b[0])
            eastbound = a[0] > 0
            target = 180 if eastbound else -180
            lo, hi = 0, curve.s13
            for _ in range(40):
                mid = (lo + hi) / 2
                position = curve.Position(mid, G.STANDARD | G.LONG_UNROLL)
                if (position["lon2"] < target) == eastbound:
                    lo = mid
                else:
                    hi = mid
            latitude = curve.Position((lo + hi) / 2)["lat2"]
            current.append([target, latitude])
            if len(current) > 1:
                output.append(current)
            current = [[-target, latitude], b[:2]]
        if len(current) > 1:
            output.append(current)
    return {"type": "MultiLineString", "coordinates": output}


@lru_cache(maxsize=8)
def query(bounds=None, catalog=None, limit=1500, simplified=True, include_related=False):
    if not global_layer().get("available"):
        return global_layer()
    features, tree, _, _ = index()
    ids = range(len(features))
    if bounds:
        w, s, e, n = bounds
        areas = [box(w, s, e, n)] if w < e else [box(w, s, 180, n), box(-180, s, e, n)]
        ids = sorted({int(i) for area in areas for i in tree.query(area)})
    candidates = [
        features[i]
        for i in ids
        if (not catalog or features[i]["properties"].get("catalog_name") == catalog)
        and (include_related or features[i]["properties"]["structure_class"] == "fault_or_unclassified")
    ]
    chosen = candidates[:limit]
    if simplified:
        chosen = [
            f
            | {
                "geometry": split_display(
                    __import__("shapely").geometry.mapping(
                        shape(f["geometry"]).simplify(0.025, preserve_topology=True)
                    )
                )
            }
            for f in chosen
        ]
    return {
        "type": "FeatureCollection",
        "features": chosen,
        "available": True,
        "total": len(candidates),
        "truncated": len(candidates) > limit,
        "simplified": simplified,
        "metadata": global_layer().get("metadata"),
        "limitations": LIMITATION
        + " Documented anticlines/synclines and spreading-ridge context are excluded from default fault queries/proximity; retained in the source inventory. Overlapping source-catalog interpretations can remain. No conflict resolution or source equivalence is implied.",
    }


def proximity(latitude, longitude, limit=5):
    features, _, limits, _ = index()
    if not features:
        return {"items": [], "available": False, "limitations": LIMITATION}
    xyz = ecef([longitude], [latitude])[0]
    delta = np.maximum(np.maximum(limits[:, :3] - xyz, xyz - limits[:, 3:]), 0)
    lower = np.linalg.norm(delta, axis=1) / 1000
    results = []
    for i in np.argsort(lower):
        if len(results) >= limit and lower[i] > results[-1]["distance_km"]:
            break
        f = features[int(i)]
        if f["properties"]["structure_class"] != "fault_or_unclassified":
            continue
        distance, point = nearest_on_segments(latitude, longitude, parts(str(f["id"])))
        results.append(
            {
                "id": str(f["id"]),
                "name": f["properties"]["name"],
                "source_catalog": f["properties"].get("catalog_name"),
                "distance_km": distance,
                "nearest_point": point,
            }
        )
        results.sort(key=lambda v: v["distance_km"])
        results = results[:limit]
    return {
        "items": results,
        "location": {"latitude": latitude, "longitude": longitude},
        "method": "WGS84 exact piecewise-geodesic minimum; conservative 3D chord-box lower bound pruning",
        "limitations": LIMITATION,
        "measurement": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"meaning": "Nearest mapped surface trace; not rupture attribution"},
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[longitude, latitude], results[0]["nearest_point"]],
                    },
                }
            ]
            if results
            else [],
        },
    }
