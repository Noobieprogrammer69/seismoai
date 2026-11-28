"""Bounded USGS ComCat product metadata. Never executes or fetches product contents."""

import hashlib
import json
import math
import re
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import httpx
from sqlalchemy import select

from .config import ROOT, utcnow
from .db import SourceRecord, session
from .durable import atomic_path, write_json

QUERY = "https://earthquake.usgs.gov/fdsnws/event/1/query"
MAX_BYTES = 3 * 1024**2
LOCK = threading.Lock()
NAMES = {
    "origin": "Origin solutions",
    "phase-data": "Seismic phase observations",
    "moment-tensor": "Moment tensor",
    "focal-mechanism": "Focal mechanism",
    "finite-fault": "Finite-fault model",
    "shakemap": "Official ShakeMap",
    "dyfi": "Did You Feel It?",
    "losspager": "Official PAGER estimates",
    "oaf": "Official aftershock forecast",
    "tectonic-summary": "Tectonic summary",
}
LIMITATION = "Current available provider product versions plus locally observed catalog revisions; not a complete historical publication archive. Product creation/update, local acquisition and earthquake origin times are different. Products can be revised or withdrawn. Third-party content retains its own rights. No causative fault assignment or SeismoAI emergency advisory."


def identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", value):
        raise ValueError("Unsupported event identifier")
    return value


def iso(value):
    try:
        if isinstance(value, bool) or not math.isfinite(float(value)):
            return None
        return datetime.fromtimestamp(float(value) / 1000, timezone.utc).isoformat().replace("+00:00", "Z")
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def safe_url(value):
    if not isinstance(value, str):
        return None
    try:
        u = urlparse(value)
        return (
            value
            if u.scheme == "https"
            and u.port in (None, 443)
            and u.hostname
            and (u.hostname == "usgs.gov" or u.hostname.endswith(".usgs.gov"))
            and not u.username
            and not u.password
            else None
        )
    except ValueError:
        return None


def validate(document, event_id):
    if document.get("type") != "Feature" or not isinstance(document.get("properties"), dict):
        raise ValueError("Invalid ComCat event detail")
    aliases = str(document["properties"].get("ids", "")).split(",")
    if document.get("id") != event_id and event_id not in aliases:
        raise ValueError("Provider event identity mismatch")
    if not isinstance(document["properties"].get("products", {}), dict):
        raise ValueError("Invalid product collection")
    geometry = document.get("geometry", {})
    coords = geometry.get("coordinates", [])
    if (
        geometry.get("type") != "Point"
        or len(coords) < 2
        or not (-180 <= coords[0] <= 180 and -90 <= coords[1] <= 90)
    ):
        raise ValueError("Invalid event detail coordinates")
    return document


def cached(event_id):
    path = ROOT / "data/manifests/event-products" / (identifier(event_id) + ".json")
    if not path.exists():
        return None
    metadata = json.loads(path.read_text())
    raw = ROOT / metadata["raw_path"]
    content = raw.read_bytes()
    if hashlib.sha256(content).hexdigest() != metadata["sha256"]:
        raise ValueError("Cached product checksum failed; preserve files and investigate")
    return validate(json.loads(content), event_id), metadata


@contextmanager
def product_lock():
    import fcntl

    with (ROOT / "artifacts/event-products.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def acquire(event_id):
    """One serialized, <=3MiB request; persisted 20/hour and 100MiB cache budgets."""
    identifier(event_id)
    with LOCK, product_lock():
        old = cached(event_id)
        if old and utcnow() - datetime.fromisoformat(old[1]["downloaded_at"].replace("Z", "")) < timedelta(
            hours=1
        ):
            return old
        manifest_dir = ROOT / "data/manifests/event-products"
        budget_path = manifest_dir / "download-budget.json"
        budget = json.loads(budget_path.read_text()) if budget_path.exists() else {"attempts": []}
        cutoff = (utcnow() - timedelta(hours=1)).isoformat() + "Z"
        attempts = [v for v in budget["attempts"] if v > cutoff]
        raw_dir = ROOT / "data/raw/event-products"
        used = sum(p.stat().st_size for p in raw_dir.rglob("*.json")) if raw_dir.exists() else 0
        if len(attempts) >= 20 or used + MAX_BYTES > 100 * 1024**2:
            raise ValueError("Product download budget reached; cached observations remain preserved")
        write_json(budget_path, {"attempts": attempts + [utcnow().isoformat() + "Z"]})
        with httpx.Client(timeout=httpx.Timeout(20, connect=8), follow_redirects=False) as client:
            with client.stream("GET", QUERY, params={"format": "geojson", "eventid": event_id}) as response:
                response.raise_for_status()
                chunks, size = [], 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise ValueError("Event detail exceeds the 3MiB request budget")
                    chunks.append(chunk)
                content = b"".join(chunks)
                source_url = str(response.url)
        document = validate(json.loads(content), event_id)
        digest = hashlib.sha256(content).hexdigest()
        path = raw_dir / event_id / (digest + ".json")
        if path.exists():
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError("Preserved product snapshot is damaged")
        else:
            with atomic_path(path, replace=False) as temporary:
                temporary.write_bytes(content)
        metadata = {
            "dataset": "ComCat event-associated product metadata",
            "provider": "USGS / named contributing networks",
            "event_id": event_id,
            "source_url": source_url,
            "downloaded_at": utcnow().isoformat() + "Z",
            "provider_updated_at": iso(document["properties"].get("updated")),
            "raw_path": str(path.relative_to(ROOT)),
            "sha256": digest,
            "bytes": len(content),
            "license": "USGS-authored data public domain; contributor rights and credits retained; linked contents not redistributed",
            "license_url": "https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits",
            "format": "USGS GeoJSON Detail",
            "processing_version": "event-products-1",
            "limitations": LIMITATION,
        }
        receipt = path.with_suffix(".manifest.json")
        if not receipt.exists():
            write_json(receipt, metadata, replace=False)
        write_json(manifest_dir / (event_id + ".json"), metadata)
        return document, metadata


def summarize(document):
    result = []
    for kind, versions in document["properties"].get("products", {}).items():
        if not isinstance(versions, list):
            continue
        candidates = [v for v in versions if isinstance(v, dict) and v.get("status") != "DELETE"]
        candidates.sort(
            key=lambda v: (float(v.get("preferredWeight") or 0), float(v.get("updateTime") or 0)),
            reverse=True,
        )
        items = []
        for position, p in enumerate(candidates[:30]):
            attributes = p.get("properties")
            contents = p.get("contents")
            properties = {
                str(k): v
                for k, v in (attributes if isinstance(attributes, dict) else {}).items()
                if isinstance(v, (str, int, float, bool)) or v is None
            }
            links = [
                {
                    "name": str(name)[:160],
                    "url": safe_url(c.get("url")),
                    "content_type": c.get("contentType"),
                    "bytes": c.get("length"),
                }
                for name, c in (contents if isinstance(contents, dict) else {}).items()
                if isinstance(c, dict) and safe_url(c.get("url"))
            ]
            items.append(
                {
                    "source": p.get("source"),
                    "code": p.get("code"),
                    "id": p.get("id"),
                    "updated_at": iso(p.get("updateTime")),
                    "status": p.get("status"),
                    "provider_weight": p.get("preferredWeight"),
                    "preferred_available": position == 0,
                    "properties": properties,
                    "links": links[:20],
                }
            )
        result.append(
            {
                "type": kind,
                "name": NAMES.get(kind, kind.replace("-", " ").capitalize()),
                "available": bool(items),
                "versions": items,
                "returned_versions": len(items),
                "source_versions": len(versions),
                "truncated": len(candidates) > len(items),
                "withdrawn_versions": sum(
                    isinstance(v, dict) and v.get("status") == "DELETE" for v in versions
                ),
            }
        )
    return result


def revisions(event_id):
    with session() as db:
        rows = db.scalars(
            select(SourceRecord)
            .where(SourceRecord.event_id == event_id)
            .order_by(SourceRecord.received_at.desc())
            .limit(100)
        ).all()
    output = []
    for r in reversed(rows):
        p, g = r.payload.get("properties", {}), r.payload.get("geometry", {})
        coords = g.get("coordinates", [])
        output.append(
            {
                "id": r.id,
                "received_at": r.received_at.isoformat() + "Z",
                "provider": r.provider,
                "provider_updated_at": iso(p.get("updated")),
                "origin_time": iso(p.get("time")),
                "magnitude": p.get("mag"),
                "magnitude_type": p.get("magType"),
                "status": p.get("status"),
                "longitude": coords[0] if len(coords) > 1 else None,
                "latitude": coords[1] if len(coords) > 1 else None,
                "depth_km": coords[2] if len(coords) > 2 else None,
            }
        )
    return {
        "items": output,
        "limit": 100,
        "limit_reached": len(rows) == 100,
        "meaning": "Local acquisition history, not original publication history; older revisions before local ingestion may be absent.",
    }


def intelligence(event_id):
    history = revisions(identifier(event_id))
    try:
        document, metadata = acquire(event_id)
        return {
            "available": True,
            "products": summarize(document),
            "metadata": metadata,
            "revisions": history,
            "official_event_url": safe_url(document["properties"].get("url")),
            "limitations": LIMITATION,
        }
    except (httpx.HTTPError, OSError, ValueError, KeyError, TypeError) as error:
        try:
            old = cached(event_id)
        except (OSError, ValueError, KeyError, TypeError):
            old = None
        return {
            "available": bool(old),
            "stale": bool(old),
            "reason": str(error),
            "products": summarize(old[0]) if old else [],
            "metadata": old[1] if old else None,
            "revisions": history,
            "limitations": LIMITATION,
        }
