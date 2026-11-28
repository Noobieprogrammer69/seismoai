"""Optional continental fault-source model context, separate from surface-trace analysis."""

import hashlib
import json
from functools import lru_cache

from shapely.geometry import box, shape
from shapely.strtree import STRtree

from .config import ROOT


@lru_cache(maxsize=1)
def layer():
    path = ROOT / "data/manifests/efsm20.json"
    if not path.exists():
        return {
            "type": "FeatureCollection",
            "features": [],
            "available": False,
            "reason": "EFSM20 model context not acquired. Run make geology-europe.",
        }
    try:
        metadata = json.loads(path.read_text())
        source = ROOT / metadata["processed_path"]
        payload = source.read_bytes()
        if hashlib.sha256(payload).hexdigest() != metadata["processed_sha256"]:
            raise ValueError("Checksum failed")
        document = json.loads(payload)
        if document["type"] != "FeatureCollection" or len(document["features"]) != metadata["records"]:
            raise ValueError("Invalid model collection")
        return document | {"available": True, "metadata": metadata}
    except (OSError, ValueError, KeyError, TypeError):
        return {
            "type": "FeatureCollection",
            "features": [],
            "available": False,
            "reason": "EFSM20 geometry or manifest missing, invalid or checksum failed; preserve damaged files and rerun acquisition.",
        }


@lru_cache(maxsize=1)
def index():
    features = layer()["features"]
    return features, STRtree([shape(f["geometry"]) for f in features])


def status():
    d = layer()
    return {"available": d["available"], "metadata": d.get("metadata"), "reason": d.get("reason")}


def query(bounds=None):
    d = layer()
    features, tree = index()
    if bounds and features:
        w, s, e, n = bounds
        areas = [box(w, s, e, n)] if w < e else [box(w, s, 180, n), box(-180, s, e, n)]
        ids = sorted({int(i) for area in areas for i in tree.query(area)})
        features = [features[i] for i in ids]
    return d | {"features": features, "total": len(features)}


def country_count(polygon):
    if not layer()["available"]:
        return None
    _, tree = index()
    return len(tree.query(polygon, predicate="intersects"))
