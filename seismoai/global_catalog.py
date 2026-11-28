"""Budgeted global monitoring/backfill. Never changes the regional training configuration."""

import hashlib
import json
from datetime import datetime, timedelta

from sqlalchemy import select

from .config import ROOT, utcnow
from .db import EarthquakeEvent, initialize, session
from .durable import atomic_path, write_json
from .ingestion import BASE, FEEDS, USGSClient, export_catalog, ingest_payload, validate_collection


def export_partition(year):
    import pandas as pd

    with session() as db:
        rows = (
            db.execute(
                select(
                    EarthquakeEvent.id,
                    EarthquakeEvent.time,
                    EarthquakeEvent.latitude,
                    EarthquakeEvent.longitude,
                    EarthquakeEvent.depth,
                    EarthquakeEvent.magnitude,
                    EarthquakeEvent.magnitude_type,
                    EarthquakeEvent.raw_hash,
                ).where(
                    EarthquakeEvent.time >= datetime(year, 1, 1),
                    EarthquakeEvent.time < datetime(year + 1, 1, 1),
                    EarthquakeEvent.event_type == "earthquake",
                )
            )
            .mappings()
            .all()
        )
    if rows:
        path = ROOT / f"data/processed/global/year={year}/catalog.parquet"
        with atomic_path(path) as tmp:
            pd.DataFrame(rows).to_parquet(tmp, index=False)


def sync_global():
    initialize()
    client = USGSClient()
    try:
        response = client.request(FEEDS["month"])
        data = response.json()
        raw_hash = hashlib.sha256(response.content).hexdigest()
        raw = ROOT / f"data/raw/usgs-global-feed-{raw_hash}.json"
        if not raw.exists():
            with atomic_path(raw, replace=False) as temporary:
                temporary.write_bytes(response.content)
        write_json(
            ROOT / "data/manifests/usgs-global-feed.json",
            {
                "dataset": "Unfiltered USGS all-month worldwide feed",
                "provider": "USGS",
                "source_url": str(response.url),
                "downloaded_at": utcnow().isoformat() + "Z",
                "raw_file": str(raw.relative_to(ROOT)),
                "checksum_sha256": raw_hash,
                "record_count": len(validate_collection(data)),
                "license": "USGS public-domain policy; contributing networks may have terms",
                "limitations": "Most recent month at acquisition. Display ingestion selects M2.5+; not a complete historical catalog.",
            },
        )
        features = [
            f
            for f in validate_collection(data)
            if f["properties"].get("mag") is not None and f["properties"]["mag"] >= 2.5
        ]
        stats = ingest_payload(
            data | {"features": features},
            str(response.url),
            {"coverage": "worldwide", "period": "month", "minmagnitude": 2.5},
        )
        write_json(
            ROOT / "artifacts/reports/global-sync.json",
            {
                "finished_at": utcnow().isoformat() + "Z",
                "origin_window": "month feed",
                "minimum_magnitude": 2.5,
                "statistics": stats,
                "limitations": "Global M2.5+ feed selection is a display budget, not completeness. Historical coverage varies. Feed updates do not reconcile all older global revisions.",
            },
        )
        for y in {utcnow().year, (utcnow() - timedelta(days=32)).year}:
            export_partition(y)
        export_catalog()  # Export remains explicitly regional for the existing trained pipeline.
        return stats
    finally:
        client.close()


def history(start_year=1970, minimum=4.5, max_records=30000, max_download_mb=100):
    """Newest years first. Resume finalized partitions; count before query; no oversized requests."""
    initialize()
    client = USGSClient()
    path = ROOT / f"data/manifests/global-history-{start_year}-{minimum}.json"
    state = (
        json.loads(path.read_text())
        if path.exists()
        else {
            "requested_start": f"{start_year}-01-01",
            "minimum_magnitude": minimum,
            "completed": {},
            "status": "new",
            "records_downloaded_total": 0,
        }
    )
    if "requested_end" not in state:
        state["requested_end"] = max(
            (key.split("/")[1] for key in state["completed"]),
            default=(utcnow() - timedelta(days=1)).isoformat(),
        )
    fixed_end = datetime.fromisoformat(state["requested_end"])
    total = 0
    download_bytes = 0
    try:

        def partition(a, b):
            nonlocal total, download_bytes
            key = a.isoformat() + "/" + b.isoformat()
            completed = state["completed"].get(key)
            if completed:
                # Rehydrate from immutable raw acquisition if resuming against a restored database.
                raw_hash = completed.get("raw_hash")
                if raw_hash:
                    raw = ROOT / f"data/raw/usgs-{raw_hash}.geojson"
                    if not raw.exists() or hashlib.sha256(raw.read_bytes()).hexdigest() != raw_hash:
                        raise ValueError(
                            f"Checkpoint raw integrity failed: {raw_hash}; preserve and investigate"
                        )
                    original = json.loads((ROOT / f"data/manifests/usgs-{raw_hash}.json").read_text())
                    from .db import SourceRecord
                    from .ingestion import normalize

                    payload = json.loads(raw.read_text())
                    record_ids = [
                        r["id"] + ":" + r["raw_hash"]
                        for r in (normalize(f) for f in validate_collection(payload))
                    ]
                    from sqlalchemy import func

                    with session() as db:
                        present = db.scalar(
                            select(func.count())
                            .select_from(SourceRecord)
                            .where(SourceRecord.id.in_(record_ids))
                        )
                    if present == len(record_ids):
                        return True
                    ingest_payload(
                        payload,
                        original["source_url"],
                        original["query"],
                        original["downloaded_at"],
                    )
                return True
            # Reuse subpartitions even if this invocation has a larger record budget.
            # A partial final year may have finer splits than its original parent interval.
            for done in list(state["completed"]):
                left, right = (datetime.fromisoformat(v) for v in done.split("/"))
                if a <= left < right <= b and (left > a or right < b):
                    return (
                        (left == a or partition(a, left))
                        and partition(left, right)
                        and (right == b or partition(right, b))
                    )
            if (max_records - total < 100 and total > 0) or download_bytes >= max_download_mb * 1024**2:
                return False
            params = {
                "starttime": a.isoformat(),
                "endtime": b.isoformat(),
                "minmagnitude": minimum,
                "eventtype": "earthquake",
            }
            count = int(client.request(BASE + "count", params | {"format": "text"}).text)
            if count > 3000 or count > max_records - total:
                if b - a < timedelta(minutes=1):
                    return False
                middle = a + (b - a) / 2
                return partition(a, middle) and partition(middle, b)
            raw_hash = None
            response = (
                client.request(
                    BASE + "query", params | {"format": "geojson", "orderby": "time-asc", "limit": 20000}
                )
                if count
                else None
            )
            if response:
                payload = response.json()
                raw_hash = hashlib.sha256(
                    json.dumps(payload, sort_keys=True, allow_nan=False).encode()
                ).hexdigest()
                received = len(validate_collection(payload))
                if received < count:
                    raise ValueError("Catalog changed during retrieval; partition not checkpointed")
                if download_bytes + len(response.content) > max_download_mb * 1024**2:
                    return False
                stats = ingest_payload(payload, str(response.url), params | {"scope": "global"})
                total += received
                download_bytes += len(response.content)
                state["records_downloaded_total"] += received
                state["last_statistics"] = stats
            state["completed"][key] = {
                "count": count,
                "raw_hash": raw_hash,
                "completed_at": utcnow().isoformat() + "Z",
            }
            state["status"] = "running"
            write_json(path, state)
            print(f"Global {key}: {count} records, invocation {total}/{max_records}", flush=True)
            return True

        for year in reversed(range(start_year, utcnow().year + 1)):
            end = min(fixed_end, datetime(year + 1, 1, 1))
            if end <= datetime(year, 1, 1):
                continue
            if not partition(datetime(year, 1, 1), end):
                state["status"] = "budget_paused"
                export_partition(year)
                break
            export_partition(year)
        else:
            state["status"] = "completed"
        state["last_run"] = {
            "received": total,
            "bytes": download_bytes,
            "finished_at": utcnow().isoformat() + "Z",
        }
        write_json(path, state)
        export_catalog()
        return state["last_run"] | {
            "status": state["status"],
            "completed_partitions": len(state["completed"]),
        }
    except Exception as error:
        state["status"] = "interrupted"
        state["error"] = str(error)
        write_json(path, state)
        raise
    finally:
        client.close()
