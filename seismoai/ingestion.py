"""Bounded, resumable USGS ingestion. Raw responses and every observed revision are retained."""

import hashlib
import json
import logging
import math
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pandas as pd
from sqlalchemy import func, select

from .config import CONFIG, ROOT, utcnow
from .db import EarthquakeEvent, IngestionJob, SourceRecord, digest_json, initialize, session
from .durable import atomic_path, write_json

LOG = logging.getLogger(__name__)
BASE = "https://earthquake.usgs.gov/fdsnws/event/1/"
FEEDS = {
    period: f"https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_{period}.geojson"
    for period in ("hour", "day", "week", "month")
}
QUALITY_KEYS = [
    "sig",
    "felt",
    "tsunami",
    "horizontalError",
    "depthError",
    "magError",
    "nst",
    "gap",
    "rms",
    "dmin",
    "net",
    "sources",
    "ids",
]


def timestamp(milliseconds):
    return datetime.fromtimestamp(float(milliseconds) / 1000, timezone.utc).replace(tzinfo=None)


def normalize(feature):
    if feature.get("type") != "Feature" or feature.get("geometry", {}).get("type") != "Point":
        raise ValueError("Expected GeoJSON Point feature")
    p = feature["properties"]
    lon, lat, depth = feature["geometry"]["coordinates"][:3]
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (lat, lon)):
        raise ValueError("Non-finite coordinate")
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("Invalid geographic coordinate")
    if depth is not None and (not isinstance(depth, (int, float)) or not math.isfinite(depth)):
        raise ValueError("Non-finite depth")
    mag = p.get("mag")
    if mag is not None and (not isinstance(mag, (int, float)) or not math.isfinite(mag)):
        raise ValueError("Non-finite magnitude")
    event_id = str(feature["id"])
    if not event_id or len(event_id) > 100:
        raise ValueError("Invalid event identifier")
    return dict(
        id=event_id,
        time=timestamp(p["time"]),
        updated=timestamp(p.get("updated") or p["time"]),
        latitude=lat,
        longitude=lon,
        depth=depth,
        magnitude=mag,
        magnitude_type=p.get("magType"),
        place=p.get("place") or "",
        source="USGS",
        url=p.get("url") or "",
        status=p.get("status") or "",
        event_type=p.get("type") or "earthquake",
        quality={k: p.get(k) for k in QUALITY_KEYS},
        raw_hash=digest_json({"properties": p, "geometry": feature["geometry"]}),
    )


def validate_collection(payload):
    if payload.get("type") != "FeatureCollection" or not isinstance(payload.get("features"), list):
        raise ValueError("Invalid USGS FeatureCollection")
    if payload.get("metadata", {}).get("status", 200) != 200:
        raise ValueError("USGS error response")
    return payload["features"]


def ingest_payload(payload, source_url, params=None, downloaded_at=None):
    features = validate_collection(payload)
    content = json.dumps(payload, sort_keys=True, allow_nan=False).encode()
    checksum = hashlib.sha256(content).hexdigest()
    raw_path = ROOT / "data/raw" / f"usgs-{checksum}.geojson"
    if raw_path.exists() and hashlib.sha256(raw_path.read_bytes()).hexdigest() != checksum:
        raw_path.rename(raw_path.with_suffix(".corrupt-" + uuid.uuid4().hex))
    if not raw_path.exists():
        with atomic_path(raw_path) as temporary:
            temporary.write_bytes(content)
    stats = dict(received=len(features), inserted=0, revised=0, unchanged=0, rejected=0, excluded_type=0)
    with session() as db:
        for feature in features:
            try:
                row = normalize(feature)
            except (KeyError, TypeError, ValueError, IndexError, OverflowError):
                stats["rejected"] += 1
                continue
            record_id = row["id"] + ":" + row["raw_hash"]
            if not db.get(SourceRecord, record_id):
                db.add(SourceRecord(id=record_id, event_id=row["id"], provider="USGS", payload=feature))
            if row["event_type"] != "earthquake":
                stats["excluded_type"] += 1
            existing = db.get(EarthquakeEvent, row["id"])
            if existing is None:
                db.add(EarthquakeEvent(**row))
                stats["inserted"] += 1
            elif existing.raw_hash != row["raw_hash"] and (
                row["updated"] > existing.updated
                or (
                    row["updated"] == existing.updated
                    and sum(v is not None for v in row["quality"].values())
                    > sum(v is not None for v in existing.quality.values())
                )
            ):
                for key, value in row.items():
                    setattr(existing, key, value)
                stats["revised"] += 1
            else:
                stats["unchanged"] += 1
    manifest = dict(
        dataset="USGS ComCat catalog",
        provider="USGS",
        source_url=source_url,
        license="USGS-authored data are public domain in the US; contributing networks may have additional terms. See DATA_SOURCES.md.",
        downloaded_at=downloaded_at or utcnow().isoformat() + "Z",
        processed_at=utcnow().isoformat() + "Z",
        query=params or {},
        checksum_sha256=checksum,
        raw_file=str(raw_path.relative_to(ROOT)),
        record_count=len(features),
        format="GeoJSON",
        processing_version="0.1.0",
        limitations=[
            "Retrospective preferred solutions; original publication times unavailable",
            "M4 download floor truncates completeness estimation below M4",
            "Mixed magnitude scales are not homogenized",
        ],
        statistics=stats,
    )
    times = [
        timestamp(f["properties"]["time"]).isoformat()
        for f in features
        if f.get("properties", {}).get("time") is not None
    ]
    manifest["covered_time"] = [min(times), max(times)] if times else []
    write_json(ROOT / "data/manifests" / f"usgs-{checksum}.json", manifest)
    return stats


class USGSClient:
    def __init__(self, transport=None, sleep=time.sleep):
        self.client = httpx.Client(
            timeout=httpx.Timeout(90, connect=15),
            headers={"User-Agent": "SeismoAI/0.1 research catalog client"},
            transport=transport,
            follow_redirects=True,
        )
        self.sleep = sleep

    def close(self):
        self.client.close()

    def request(self, url, params=None):
        for attempt in range(4):
            try:
                response = self.client.get(url, params=params)
                response.raise_for_status()
                return response
            except (httpx.RequestError, httpx.HTTPStatusError) as exc:
                if (
                    isinstance(exc, httpx.HTTPStatusError)
                    and exc.response.status_code < 500
                    and exc.response.status_code != 429
                ):
                    raise
                if attempt == 3:
                    raise
                self.sleep(min(2**attempt, 16))
        raise RuntimeError("Unreachable")

    def catalog(self, start, end, min_magnitude=None, updated_after=None):
        west, south, east, north = CONFIG["bounds"]
        buffer = CONFIG["buffer_degrees"]
        common = dict(
            minlatitude=max(-90, south - buffer),
            maxlatitude=min(90, north + buffer),
            minlongitude=max(-180, west - buffer),
            maxlongitude=min(180, east + buffer),
            minmagnitude=CONFIG["download_min_magnitude"] if min_magnitude is None else min_magnitude,
            eventtype="earthquake",
        )
        if updated_after:
            common["updatedafter"] = updated_after.isoformat()
        total = dict(
            received=0, inserted=0, revised=0, unchanged=0, rejected=0, excluded_type=0, partitions=0
        )
        job_id = uuid.uuid4().hex
        with session() as db:
            db.add(
                IngestionJob(
                    id=job_id,
                    details={
                        "start": start.isoformat(),
                        "end": end.isoformat(),
                        "provider": "USGS",
                        "query": common,
                    },
                )
            )
        try:

            def partition(left, right):
                params = common | {"starttime": left.isoformat(), "endtime": right.isoformat()}
                key = digest_json(params)
                checkpoint = ROOT / "data/manifests" / f"checkpoint-{key}.json"
                # Only finalized historical ranges are cached. Recent ranges are refreshed for revisions.
                if checkpoint.exists() and right < utcnow() - timedelta(days=30) and not updated_after:
                    try:
                        completed = json.loads(checkpoint.read_text())
                        manifests = [
                            json.loads(p.read_text()) for p in (ROOT / "data/manifests").glob("usgs-*.json")
                        ]
                        matching = [m for m in manifests if m.get("query") == params]
                        valid = completed.get("count") == 0 or bool(matching)
                        valid = valid and sum(m["record_count"] for m in matching) >= completed["count"]
                        for m in matching:
                            raw = ROOT / m["raw_file"]
                            valid = (
                                valid
                                and raw.exists()
                                and hashlib.sha256(raw.read_bytes()).hexdigest() == m["checksum_sha256"]
                            )
                        if valid:
                            # Replaying local raw records also recovers a restored/empty DB, without a download.
                            for m in matching:
                                ingest_payload(
                                    json.loads((ROOT / m["raw_file"]).read_text()),
                                    m["source_url"],
                                    params,
                                    downloaded_at=m.get("downloaded_at"),
                                )
                            return
                    except (ValueError, KeyError, OSError):
                        LOG.warning("Partition checkpoint incomplete; recovering this partition only")
                count = int(self.request(BASE + "count", params | {"format": "text"}).text.strip())
                if count > 15000 or (right - left > timedelta(days=1825) and not updated_after):
                    if right - left <= timedelta(seconds=1):
                        raise ValueError("Query exceeds safe event budget within one second")
                    middle = left + (right - left) / 2
                    partition(left, middle)
                    partition(middle, right)
                    return
                page = 1
                received = 0
                while received < count:
                    query = params | {
                        "format": "geojson",
                        "orderby": "time-asc",
                        "limit": 15000,
                        "offset": page,
                    }
                    response = self.request(BASE + "query", query)
                    payload = response.json()
                    n = len(validate_collection(payload))
                    if n == 0:
                        raise ValueError("Catalog changed or empty page; checkpoint not advanced")
                    stats = ingest_payload(payload, str(response.url), params)
                    for k in stats:
                        total[k] += stats[k]
                    received += n
                    page += n
                write_json(
                    checkpoint, {"query": params, "count": count, "completed_at": utcnow().isoformat()}
                )
                total["partitions"] += 1
                LOG.info("Downloaded partition %s to %s: %s records", left, right, received)

            partition(start, end)
            export_catalog()
            with session() as db:
                job = db.get(IngestionJob, job_id)
                job.status, job.finished_at, job.details = "completed", utcnow(), job.details | total
            return total
        except Exception as exc:
            with session() as db:
                job = db.get(IngestionJob, job_id)
                job.status, job.finished_at, job.details = (
                    "failed",
                    utcnow(),
                    {"error": str(exc), "progress": total},
                )
            raise

    def sync(self):
        # Feed refresh catches recent additions; updatedafter catches revisions to older events.
        payload = self.request(FEEDS["month"]).json()
        west, south, east, north = CONFIG["bounds"]
        b = CONFIG["buffer_degrees"]
        features = validate_collection(payload)
        filtered = [
            f
            for f in features
            if west - b <= f["geometry"]["coordinates"][0] <= east + b
            and south - b <= f["geometry"]["coordinates"][1] <= north + b
            and (f["properties"].get("mag") or -10) >= CONFIG["download_min_magnitude"]
        ]
        regional = dict(
            payload, features=filtered, metadata=dict(payload.get("metadata", {}), count=len(filtered))
        )
        ingest_payload(regional, FEEDS["month"], {"regional_filter": CONFIG["bounds"], "buffer": b})
        with session() as db:
            last = db.scalar(
                select(func.max(IngestionJob.finished_at)).where(IngestionJob.status == "completed")
            )
        return self.catalog(
            datetime(1900, 1, 1),
            utcnow(),
            updated_after=(last or utcnow() - timedelta(days=7)) - timedelta(days=1),
        )


def export_catalog():
    with session() as db:
        w, s, e, n = CONFIG["bounds"]
        buffer = CONFIG["buffer_degrees"]
        events = db.scalars(
            select(EarthquakeEvent)
            .where(
                EarthquakeEvent.longitude.between(w - buffer, e + buffer),
                EarthquakeEvent.latitude.between(s - buffer, n + buffer),
                EarthquakeEvent.magnitude >= CONFIG["download_min_magnitude"],
            )
            .order_by(EarthquakeEvent.time)
        ).all()
        rows = [
            {
                k: getattr(e, k)
                for k in (
                    "id",
                    "time",
                    "updated",
                    "first_seen",
                    "latitude",
                    "longitude",
                    "depth",
                    "magnitude",
                    "magnitude_type",
                    "place",
                    "status",
                    "event_type",
                    "raw_hash",
                )
            }
            for e in events
        ]
    if rows:
        frame = pd.DataFrame(rows)
        with atomic_path(ROOT / "data/processed/catalog.parquet") as temporary:
            frame.to_parquet(temporary, index=False)
        quality = {
            "records": len(rows),
            "earthquakes": int((frame.event_type == "earthquake").sum()),
            "coverage": [str(frame.time.min()), str(frame.time.max())],
            "missing": {c: int(v) for c, v in frame.isna().sum().items()},
            "magnitude_types": frame.magnitude_type.value_counts().to_dict(),
            "depth_range_km": [float(frame.depth.min()), float(frame.depth.max())],
            "magnitude_range": [float(frame.magnitude.min()), float(frame.magnitude.max())],
            "generated_at": utcnow().isoformat() + "Z",
            "catalog_hash": digest_json(frame[["id", "raw_hash"]].values.tolist()),
        }
        write_json(ROOT / "artifacts/reports/data-quality.json", quality)
        return quality
    return {"records": 0, "coverage": []}


def import_file(path, source_url=BASE + "query"):
    initialize()
    stats = ingest_payload(json.loads(Path(path).read_text()), source_url)
    export_catalog()
    return stats
