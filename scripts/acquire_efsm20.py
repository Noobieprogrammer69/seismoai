"""Acquire the public INGV model top-edge layer; never recast it as surface mapping."""

import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from shapely.geometry import shape

from seismoai.config import ROOT, utcnow
from seismoai.durable import atomic_path, write_json

SERVICE = "https://services.seismofaults.eu/EFSM20/ows"
PAGE = "https://seismofaults.eu/efsm20"
README = "https://seismofaults.eu/images/downloads/efsm20/EFSM20_README.txt"
PARAMS = {
    "service": "WFS",
    "version": "2.0.0",
    "request": "GetFeature",
    "typeNames": "EFSM20:efsm20_cf_top",
    "outputFormat": "application/json",
    "srsName": "EPSG:4326",
    "count": 2000,
}


def bounded(client, url, params=None):
    for attempt in range(3):
        try:
            with client.stream("GET", url, params=params) as response:
                response.raise_for_status()
                chunks, size = [], 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > 16 * 1024**2:
                        raise ValueError("EFSM20 response exceeds 16 MiB budget")
                    chunks.append(chunk)
                return b"".join(chunks), str(response.url)
        except (httpx.RequestError, httpx.HTTPStatusError) as error:
            if isinstance(error, httpx.HTTPStatusError) and error.response.status_code < 500:
                raise
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def acquire():
    manifest_path = ROOT / "data/manifests/efsm20.json"
    old = json.loads(manifest_path.read_text()) if manifest_path.exists() else None
    raw = ROOT / "data/raw/geology/efsm20-cf-top.geojson"
    notice = ROOT / "data/raw/geology/EFSM20_README.txt"
    reused_raw = bool(old and raw.exists())
    if reused_raw:
        payload = raw.read_bytes()
        if hashlib.sha256(payload).hexdigest() != old["sha256"]:
            raise ValueError("EFSM20 raw checksum failed; preserve and investigate")
        downloaded, url = old["downloaded_at"], old["query_url"]
        if not notice.exists() or hashlib.sha256(notice.read_bytes()).hexdigest() != old["notice_sha256"]:
            raise ValueError("EFSM20 license notice missing or damaged; preserve and investigate")
    else:
        with httpx.Client(timeout=httpx.Timeout(60, connect=15), follow_redirects=True) as client:
            payload, url = bounded(client, SERVICE, PARAMS)
            text, _ = bounded(client, README)
        with atomic_path(notice) as temporary:
            temporary.write_bytes(text)
        with atomic_path(raw) as temporary:
            temporary.write_bytes(payload)
        downloaded = utcnow().isoformat() + "Z"
    document = json.loads(payload)
    if document.get("type") != "FeatureCollection":
        raise ValueError("EFSM20 did not return GeoJSON")
    features = document["features"]
    if len(features) != document.get("numberMatched") or len(features) >= PARAMS["count"]:
        raise ValueError("EFSM20 response is incomplete or exceeds configured record budget")
    seen = set()
    for f in features:
        geometry = shape(f["geometry"])
        if (
            geometry.is_empty
            or not geometry.is_valid
            or geometry.geom_type not in {"LineString", "MultiLineString"}
        ):
            raise ValueError("Invalid model top-edge geometry")
        w, s, e, n = geometry.bounds
        if not (-180 <= w <= e <= 180 and -90 <= s <= n <= 90):
            raise ValueError("EFSM20 geometry is not longitude/latitude")
        p = f["properties"]
        identifier = str(p["idfs"])
        if identifier in seen:
            raise ValueError("Duplicate EFSM20 source ID")
        seen.add(identifier)
        p["source_feature_id"] = f["id"]
        f["id"] = "efsm20:" + identifier
        p["display_name"] = "EFSM20 source " + identifier
        p["geometry_role"] = "modeled_top_edge_horizontal_projection"
        f["bbox"] = [w, s, e, n]
    processed = ROOT / "data/processed/geology/efsm20-models.geojson"
    write_json(processed, {"type": "FeatureCollection", "features": features})
    write_json(
        manifest_path,
        {
            "dataset": "European Fault-Source Model 2020 crustal source top edges",
            "provider": "INGV / Basili et al.",
            "source_url": PAGE,
            "query_url": url,
            "license": "CC BY 4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "publication": "EFSM20 dataset (2022); method Basili et al. (2024)",
            "reference": "https://doi.org/10.13127/efsm20",
            "method_reference": "https://doi.org/10.5194/nhess-24-3945-2024",
            "downloaded_at": downloaded,
            "version": "EFSM20",
            "records": len(features),
            "query": PARAMS,
            "source_response_timestamp": document.get("timeStamp"),
            "raw_path": str(raw.relative_to(ROOT)),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "notice_path": str(notice.relative_to(ROOT)),
            "notice_sha256": hashlib.sha256(notice.read_bytes()).hexdigest(),
            "processed_path": str(processed.relative_to(ROOT)),
            "processed_sha256": hashlib.sha256(processed.read_bytes()).hexdigest(),
            "processing_version": "efsm20-context-1",
            "geometry_role": "modeled_top_edge_horizontal_projection",
            "limitations": "Continental fault-source models, not measured surface traces. Top edges may be buried. Separate from GEM and fault-distance calculations. Source interpretations may overlap. No completeness, rupture timing, forecast skill or site-safety assertion. Original source parameters retained; maximum modeled magnitude is not a prediction.",
        },
    )
    print(
        json.dumps(
            {
                "records": len(features),
                "raw_bytes": len(payload),
                "downloaded_at": downloaded,
                "reused_raw": reused_raw,
            }
        )
    )


if __name__ == "__main__":
    acquire()
