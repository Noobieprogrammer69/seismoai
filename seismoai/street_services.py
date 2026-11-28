"""Opt-in, bounded public street/geocoding requests. No image proxy, token or paid fallback."""

import hashlib
import json
import math
import re
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from urllib.parse import urlparse
from uuid import UUID

import httpx

from .config import ROOT, utcnow
from .durable import write_json
from .geology import G

KV = "https://api.kartaview.org/2.0/photo/"
GEOCODE = "https://nominatim.openstreetmap.org/search"
KV_CREDIT = "© Telenav and OpenStreetCam Contributors / KartaView · CC BY-SA 4.0"
CACHE = ROOT / ".cache/street-services"


@contextmanager
def request_lock():
    import fcntl

    CACHE.mkdir(parents=True, exist_ok=True)
    with (CACHE / "requests.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def request_json(provider, url, params):
    """One outstanding provider request, persisted budgets, <=4MiB; cache metadata only."""
    key = hashlib.sha256(json.dumps([provider, url, params], sort_keys=True).encode()).hexdigest()
    path = CACHE / (key + ".json")
    with request_lock():
        if path.exists():
            try:
                saved = json.loads(path.read_text())
            except (ValueError, OSError):
                saved = {"at": "1900-01-01", "data": None}
            if utcnow() - datetime.fromisoformat(saved["at"]) < timedelta(
                seconds=86400 if provider == "geocode" else 300
            ):
                return saved["data"]
        budget_path = CACHE / "budget.json"
        budget = json.loads(budget_path.read_text()) if budget_path.exists() else {}
        now = time.time()
        attempts = [v for v in budget.get(provider, []) if now - v < 3600]
        if len(attempts) >= (60 if provider == "geocode" else 90):
            raise ValueError("Local hourly request budget reached. Use cached results or retry later.")
        cooldown = 1.1 if provider == "geocode" else 0.5
        if attempts and now - attempts[-1] < cooldown:
            time.sleep(cooldown - (now - attempts[-1]))
            now = time.time()
        budget[provider] = attempts + [now]
        write_json(budget_path, budget)
        with httpx.Client(
            timeout=httpx.Timeout(18, connect=8),
            follow_redirects=False,
            headers={"User-Agent": "SeismoAI-local-research/0.1 (interactive geographic exploration)"},
        ) as client:
            with client.stream("GET", url, params=params) as response:
                response.raise_for_status()
                parts, length = [], 0
                for part in response.iter_bytes():
                    length += len(part)
                    if length > 4 * 1024**2:
                        raise ValueError("Provider response exceeded the local metadata budget")
                    parts.append(part)
        data = json.loads(b"".join(parts))
        write_json(path, {"at": utcnow().isoformat(), "data": data})
        # Only disposable local query caches are evicted, never scientific raw data or user locations.
        for old in sorted(CACHE.glob("*.json"), key=lambda p: p.stat().st_mtime)[:-500]:
            if old.name != "budget.json":
                old.unlink(missing_ok=True)
        return data


def safe_image_url(value):
    if not isinstance(value, str):
        return None
    try:
        u = urlparse(value)
        host = u.hostname or ""
        return (
            value
            if (
                u.scheme == "https"
                and u.port in (None, 443)
                and not u.username
                and not u.password
                and (re.fullmatch(r"storage\d+\.openstreetcam\.org", host) or host == "cdn.kartaview.org")
            )
            else None
        )
    except ValueError:
        return None


def normalize_karta(row):
    """Keep original provider fields; never promote upload time into capture time or unblurred assets."""
    try:
        lat, lon = float(row["lat"]), float(row["lng"])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None
        identifier = str(row["id"])
        if not identifier.isdecimal():
            return None
        sequence = row.get("sequence") or {}
        if sequence.get("status") in ("delete_queue", "deleted"):
            return None
        if (
            row.get("autoImgProcessingStatus") != "FINISHED"
            or row.get("autoImgProcessingResult") != "BLURRED"
        ):
            return None
        url = safe_image_url(row.get("fileurlLTh")) or safe_image_url(row.get("fileurlProc"))
        if not url:
            return None
        heading = float(row["heading"]) if row.get("heading") is not None else None
        captured = row.get("shotDate")
        if captured and captured.startswith("0000"):
            captured = None
        return {
            "id": identifier,
            "provider": "kartaview",
            "latitude": lat,
            "longitude": lon,
            "captured_at": captured,
            "capture_timezone": "Provider timezone unspecified",
            "heading": heading % 360 if heading is not None and math.isfinite(heading) else None,
            "panorama": row.get("projection") == "SPHERE" and float(row.get("fieldOfView") or 0) >= 359,
            "projection": row.get("projection") or "unspecified",
            "sequence_id": str(row.get("sequenceId") or sequence.get("id") or ""),
            "sequence_index": int(row["sequenceIndex"]) if row.get("sequenceIndex") is not None else None,
            "creator": "Contributor " + str(sequence["userId"])
            if sequence.get("userId")
            else "Contributor not supplied",
            "location_name": sequence.get("address"),
            "accuracy_m": None,
            "image_url": url,
            "source_url": KV + identifier,
            "attribution": KV_CREDIT,
            "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
            "provider_metadata": {
                k: v for k, v in row.items() if not k.lower().startswith("fileurl") or v == url
            },
        }
    except (ValueError, TypeError, KeyError):
        return None


def karta(kind, latitude=None, longitude=None, radius_m=250, identifier=None, sequence=None, index=None):
    params = {"itemsPerPage": 30, "page": 1, "join": "sequence"}
    url = KV
    if kind == "nearby":
        params.update(lat=latitude, lng=longitude, radius=radius_m)
    elif kind == "image":
        if not str(identifier).isdecimal():
            raise ValueError("Invalid KartaView image identifier")
        url += str(identifier)
    elif kind == "sequence":
        if not str(sequence).isdecimal() or index is None:
            raise ValueError("A source sequence and frame index are required")
        params.update(sequenceId=sequence, sequenceIndex=index, itemsPerPage=1)
    else:
        raise ValueError("Unsupported imagery operation")
    try:
        data = request_json("kartaview", url, params)
        if kind == "sequence":
            # Sequence indices are source ranks, not page offsets. Gaps remain gaps.
            rows = []
            for rank in (max(0, index - 1), index, index + 1):
                part = (
                    data
                    if rank == index
                    else request_json("kartaview", url, params | {"sequenceIndex": rank})
                )
                if part.get("status", {}).get("apiCode") not in (600, 601):
                    raise ValueError("Sequence metadata unavailable")
                rows.extend((part.get("result") or {}).get("data", []))
            data = {"status": {"apiCode": 600}, "result": {"data": rows}}
        status = data.get("status", {})
        if status.get("apiCode") not in (600, 601):
            raise ValueError("KartaView rejected this request; no coverage conclusion is possible")
        result = data.get("result") or {}
        rows = result.get("data", []) if kind != "image" else [result.get("data", result)]
        images = [image for row in rows[:30] if isinstance(row, dict) and (image := normalize_karta(row))]
        discarded = 0
        if kind == "nearby":
            for image in images:
                image["distance_m"] = G.Inverse(latitude, longitude, image["latitude"], image["longitude"])[
                    "s12"
                ]
            retained = [v for v in images if v["distance_m"] <= radius_m]
            discarded = len(images) - len(retained)
            images = sorted(retained, key=lambda v: v["distance_m"])
        if kind == "image":
            images = [v for v in images if v["id"] == identifier]
        if kind == "sequence":
            images = sorted(
                (v for v in images if v["sequence_id"] == sequence), key=lambda v: v["sequence_index"] or 0
            )
        return {
            "status": "available" if images else "unavailable" if discarded else "no_images",
            "provider": "kartaview",
            "images": images,
            "discarded_outside_radius": discarded,
            "reason": "Provider returned positions outside the requested radius; discarded without inferring absent coverage."
            if discarded and not images
            else None,
            "has_more": bool(result.get("hasMoreData")),
            "fetched_at": utcnow().isoformat() + "Z",
            "source_url": KV,
            "attribution": KV_CREDIT,
            "limitations": "Bounded metadata sample; uneven coverage, unquantified positioning accuracy. Only provider-processed blurred images. No photo is evidence of structural safety or earthquake damage.",
        }
    except (httpx.HTTPError, ValueError, OSError, KeyError, TypeError):
        return {
            "status": "unavailable",
            "provider": "kartaview",
            "images": [],
            "reason": "KartaView request failed, was limited or could not be validated. No absence of imagery is inferred; use the geographic map or retry later.",
        }


def geocode(query):
    data = request_json("geocode", GEOCODE, {"q": query, "format": "jsonv2", "limit": 5, "addressdetails": 1})
    if not isinstance(data, list):
        raise ValueError("Geocoder response could not be validated")
    items = []
    for row in data[:5]:
        try:
            lat, lon = float(row["lat"]), float(row["lon"])
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                items.append(
                    {
                        "name": row["display_name"],
                        "latitude": lat,
                        "longitude": lon,
                        "address": row.get("address"),
                        "source_id": str(row.get("osm_type", "")) + str(row.get("osm_id", "")),
                    }
                )
        except (ValueError, KeyError, TypeError):
            continue
    return {
        "items": items,
        "attribution": "© OpenStreetMap contributors · ODbL / Nominatim",
        "source_url": "https://www.openstreetmap.org/copyright",
        "privacy": "Only an explicit submitted query is sent to Nominatim. Local query results cached up to one day. No autocomplete requests.",
    }


PANORAMAX = "https://api.panoramax.xyz/api/search"
PANORAMAX_HOSTS = {
    "panoramax.openstreetmap.fr",
    "panoramax.ign.fr",
    "panoramax.mapcomplete.org",
    "panoramax-storage-public-fast.s3.gra.perf.cloud.ovh.net",
}


def panorama_id(value):
    return str(UUID(str(value)))


def normalize_panoramax(raw):
    """Only public processed imagery and explicitly supported licenses/camera models."""
    try:
        identifier, sequence = panorama_id(raw["id"]), panorama_id(raw["collection"])
        lon, lat = raw["geometry"]["coordinates"][:2]
        if raw["geometry"]["type"] != "Point" or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None
        prop = raw["properties"]
        if prop.get("geovisio:status") != "ready" or prop.get("geovisio:visibility") != "anyone":
            return None
        if prop.get("license") != "CC-BY-SA-4.0":
            return None  # Add another license only after reviewing its obligations.
        asset = raw["assets"]["sd"]["href"]  # Processed 2048px; never originals/HD archives.
        u = urlparse(asset)
        if (
            u.scheme != "https"
            or u.hostname not in PANORAMAX_HOSTS
            or u.port not in (None, 443)
            or u.username
            or u.password
        ):
            return None
        orientation = prop.get("pers:interior_orientation") or {}
        panoramic = orientation.get("field_of_view") == 360
        creator = (
            ", ".join(
                v["name"]
                for v in raw.get("providers", [])
                if "producer" in v.get("roles", []) and isinstance(v.get("name"), str)
            )
            or "Contributor not supplied"
        )
        heading = prop.get("view:azimuth")
        return {
            "id": identifier,
            "provider": "panoramax",
            "latitude": lat,
            "longitude": lon,
            "captured_at": prop.get("datetime"),
            "capture_timezone": "Source ISO8601 offset",
            "heading": heading if isinstance(heading, (int, float)) and math.isfinite(heading) else None,
            "panorama": panoramic,
            "projection": "equirectangular" if panoramic else "perspective",
            "sequence_id": sequence,
            "sequence_index": prop.get("geovisio:rank_in_collection"),
            "creator": creator,
            "accuracy_m": prop.get("quality:horizontal_accuracy"),
            "image_url": asset,
            "source_url": "https://api.panoramax.xyz/api/collections/" + sequence + "/items/" + identifier,
            "attribution": "Panoramax · " + creator + " · CC BY-SA 4.0",
            "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
            # Keep scientific camera metadata, not generated scene descriptions or EXIF private paths.
            "provider_metadata": {
                "collection": sequence,
                "orientation": orientation,
                "pitch": prop.get("pers:pitch"),
                "roll": prop.get("pers:roll"),
                "navigation": {
                    v["rel"]: v.get("id") for v in raw.get("links", []) if v.get("rel") in ("prev", "next")
                },
            },
        }
    except (KeyError, TypeError, ValueError):
        return None


def panoramax(kind, latitude=None, longitude=None, radius_m=250, identifier=None):
    try:
        if kind in ("image", "sequence"):
            data = request_json("panoramax", PANORAMAX, {"ids": panorama_id(identifier), "limit": 1})
        else:
            delta = radius_m / 110000
            width = min(180, delta / max(0.001, math.cos(math.radians(latitude))))
            # At the date line split the bbox. Radius validation below remains WGS84.
            west, east = longitude - width, longitude + width
            boxes = [(max(-180, west), min(180, east))]
            if west < -180:
                boxes.append((west + 360, 180))
            if east > 180:
                boxes.append((-180, east - 360))
            features = []
            for a, b in boxes:
                part = request_json(
                    "panoramax",
                    PANORAMAX,
                    {
                        "bbox": f"{a},{max(-90, latitude - delta)},{b},{min(90, latitude + delta)}",
                        "limit": 30,
                    },
                )
                features.extend(part["features"][:30])
            data = {"features": features}
        images = list({v["id"]: v for f in data["features"][:60] if (v := normalize_panoramax(f))}.values())
        if kind in ("image", "sequence"):
            images = [v for v in images if v["id"] == identifier]
        if kind == "sequence" and images:
            current = images[0]
            for adjacent in current["provider_metadata"]["navigation"].values():
                if adjacent:
                    part = request_json("panoramax", PANORAMAX, {"ids": panorama_id(adjacent), "limit": 1})
                    images.extend(
                        v
                        for f in part["features"][:1]
                        if (v := normalize_panoramax(f)) and v["sequence_id"] == current["sequence_id"]
                    )
        if kind == "nearby":
            for image in images:
                image["distance_m"] = G.Inverse(latitude, longitude, image["latitude"], image["longitude"])[
                    "s12"
                ]
            images = sorted(
                (v for v in images if v["distance_m"] <= radius_m),
                key=lambda v: (not v["panorama"], v["distance_m"]),
            )
        return {
            "status": "available" if images else "no_images",
            "provider": "panoramax",
            "images": images,
            "reason": "Bounded metadata sample; only supported public processed CC BY-SA 4.0 assets. No complete coverage inference.",
            "source_url": PANORAMAX,
        }
    except (httpx.HTTPError, ValueError, OSError, KeyError, TypeError):
        return {
            "status": "unavailable",
            "provider": "panoramax",
            "images": [],
            "reason": "Panoramax request failed, was limited or has unsupported metadata/assets. No coverage conclusion is possible.",
        }
