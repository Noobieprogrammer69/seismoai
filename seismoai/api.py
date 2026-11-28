import csv
import io
import json
import logging
import os
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import httpx
import psutil
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy import func, select

from .analysis import aftershocks, anomalies, clusters, historical_analysis, read_report
from .config import CONFIG, DISCLAIMER, ROOT, utcnow
from .db import EarthquakeEvent, Forecast, IngestionJob, ModelVersion, ProspectiveResult, initialize, session
from .jobs import jobs, recover_interrupted, submit

LOG = logging.getLogger("seismoai.api")


@asynccontextmanager
async def lifespan(_app):
    initialize()
    recover_interrupted()
    from .forecasting import recover_archive_files

    recover_archive_files()
    from .competition_recovery import recover

    recover()
    yield


app = FastAPI(title="SeismoAI Research API", version="0.1.0", description=DISCLAIMER, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("WEB_ORIGIN", "http://localhost:3100")],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)
requests_by_client = defaultdict(deque)


@app.middleware("http")
async def request_guard(request, call_next):
    identity = request.client.host if request.client else "unknown"
    now = time.monotonic()
    history = requests_by_client[identity]
    while history and history[0] < now - 60:
        history.popleft()
    if len(history) >= 240:
        return JSONResponse(
            {"error": {"code": "rate_limited", "message": "Request limit exceeded; retry in one minute"}},
            status_code=429,
            headers={"Retry-After": "60"},
        )
    history.append(now)
    if len(requests_by_client) > 10000:
        for key in list(requests_by_client):
            if not requests_by_client[key] or requests_by_client[key][-1] < now - 60:
                del requests_by_client[key]
    started = time.monotonic()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    LOG.info(
        "%s",
        {
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "seconds": round(time.monotonic() - started, 4),
        },
    )
    return response


@app.exception_handler(HTTPException)
async def http_error(_request, exc):
    return JSONResponse(
        {"error": {"code": exc.status_code, "message": exc.detail}}, status_code=exc.status_code
    )


@app.exception_handler(ValueError)
async def value_error(_request, exc):
    return JSONResponse({"error": {"code": "unavailable", "message": str(exc)}}, status_code=409)


def admin(authorization: str | None = Header(default=None)):
    expected = os.getenv("SEISMOAI_ADMIN_TOKEN", "")
    if len(expected) < 24:
        raise HTTPException(
            503,
            "Administrative operations disabled. Set an admin token of at least 24 characters in .env and restart.",
        )
    supplied = (authorization or "").removeprefix("Bearer ")
    if not authorization or not secrets.compare_digest(supplied, expected):
        raise HTTPException(401, "Valid admin bearer token required")


def event_json(event):
    return {
        name: getattr(event, name)
        for name in (
            "id",
            "latitude",
            "longitude",
            "depth",
            "magnitude",
            "magnitude_type",
            "place",
            "source",
            "url",
            "status",
            "event_type",
            "quality",
        )
    } | {
        "time": event.time.isoformat() + "Z",
        "updated": event.updated.isoformat() + "Z",
        "first_seen": event.first_seen.isoformat() + "Z",
    }


def naive(value):
    return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value


@app.get("/api/health")
def health():
    with session() as db:
        db.execute(select(1))
    return {"status": "ok", "version": "0.1.0", "time": utcnow().isoformat() + "Z", "disclaimer": DISCLAIMER}


@app.get("/api/location/intelligence")
def location_intelligence(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(100, ge=1, le=500),
):
    from .location import analyze

    return analyze(latitude, longitude, radius_km)


@app.get("/api/street/nearby")
def street_nearby(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_m: int = Query(250, ge=10, le=500),
):
    from .street_services import karta

    return karta("nearby", latitude, longitude, radius_m)


@app.get("/api/street/images/{identifier}")
def street_image(identifier: str):
    from .street_services import karta

    if not identifier.isdecimal() or len(identifier) > 30:
        raise HTTPException(422, "Unsupported image identifier")
    return karta("image", identifier=identifier)


@app.get("/api/street/sequence/{identifier}")
def street_sequence(identifier: str, index: int = Query(0, ge=0, le=1000000)):
    from .street_services import karta

    if not identifier.isdecimal() or len(identifier) > 30:
        raise HTTPException(422, "Unsupported sequence identifier")
    return karta("sequence", sequence=identifier, index=index)


@app.get("/api/street/panoramax/nearby")
def street_panoramax_nearby(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_m: int = Query(250, ge=10, le=500),
):
    from .street_services import panoramax

    return panoramax("nearby", latitude, longitude, radius_m)


@app.get("/api/street/panoramax/images/{identifier}")
def street_panoramax_image(identifier: str, sequence: bool = False):
    from .street_services import panorama_id, panoramax

    try:
        panorama_id(identifier)
    except ValueError:
        raise HTTPException(422, "Unsupported Panoramax identifier") from None
    return panoramax("sequence" if sequence else "image", identifier=identifier)


@app.get("/api/geocode")
def explicit_geocode(q: str = Query(..., min_length=3, max_length=160)):
    from .street_services import geocode

    if len(q.strip()) < 3:
        raise HTTPException(422, "Enter at least three non-whitespace search characters")
    try:
        return geocode(q.strip())
    except (httpx.HTTPError, ValueError, OSError):
        raise HTTPException(
            503,
            "Public geocoder unavailable or locally throttled. Use bundled places/coordinates or retry later.",
        ) from None


@app.get("/api/street/profile")
def street_profile(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(50, ge=1, le=200),
    days: int = Query(3650, ge=1, le=36525),
    minimum: float = Query(4.5, ge=0, le=10),
    inventory: str = Query("global", pattern="^(global|philippines)$"),
):
    from .street_profile import profile

    return profile(latitude, longitude, radius_km, days, minimum, inventory)


@app.get("/api/street/assistant")
def street_assistant(
    question: str = Query(..., min_length=3, max_length=500),
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(50, ge=1, le=200),
    days: int = Query(3650, ge=1, le=36525),
    minimum: float = Query(4.5, ge=0, le=10),
    inventory: str = Query("global", pattern="^(global|philippines)$"),
    bearing: float | None = Query(None, ge=0, le=360),
):
    from .street_profile import explain, profile

    return explain(question, profile(latitude, longitude, radius_km, days, minimum, inventory), bearing)


@app.get("/api/street/section")
def street_section(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    bearing: float = Query(90, ge=0, le=360),
    length_km: float = Query(300, ge=10, le=1000),
    width_km: float = Query(50, ge=1, le=250),
):
    from .geology import G

    a = G.Direct(latitude, longitude, bearing + 180, length_km * 500)
    b = G.Direct(latitude, longitude, bearing, length_km * 500)
    return {
        "start_latitude": a["lat2"],
        "start_longitude": a["lon2"],
        "end_latitude": b["lat2"],
        "end_longitude": b["lon2"],
        "width_km": width_km,
    }


@app.get("/api/research/v2")
def research_upgrade():
    pointer = ROOT / "artifacts/research/latest.json"
    if not pointer.exists():
        return {"available": False, "reason": "No completed v2 experiment"}
    info = json.loads(pointer.read_text())
    path = ROOT / info["directory"] / "report.json"
    if __import__("hashlib").sha256(path.read_bytes()).hexdigest() != info["report_sha256"]:
        raise ValueError("Research report integrity check failed")
    return json.loads(path.read_text()) | {"available": True}


@app.get("/api/research/aftershock-benchmark")
def aftershock_development_benchmark():
    from .research_reports import aftershock_report

    return aftershock_report()


@app.get("/api/earthquakes")
def earthquakes(
    limit: int = Query(100, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    provider: str | None = None,
    review_status: str | None = None,
    min_magnitude: float = Query(4, ge=-2, le=10),
    max_magnitude: float = Query(10, ge=-2, le=10),
    min_depth: float = Query(0, ge=-10, le=1000),
    max_depth: float = Query(800, ge=0, le=1000),
    start: datetime | None = None,
    end: datetime | None = None,
    west: float = Query(115, ge=-180, le=180),
    east: float = Query(129, ge=-180, le=180),
    south: float = Query(3, ge=-90, le=90),
    north: float = Query(23, ge=-90, le=90),
):
    if (
        min_magnitude > max_magnitude
        or min_depth > max_depth
        or (start and end and naive(start) >= naive(end))
    ):
        raise HTTPException(422, "Minimum filters must precede maximum filters")
    if west == east or south >= north:
        raise HTTPException(422, "Minimum bounds must precede maximum bounds")
    conditions = [
        EarthquakeEvent.magnitude >= min_magnitude,
        EarthquakeEvent.magnitude <= max_magnitude,
        EarthquakeEvent.depth >= min_depth,
        EarthquakeEvent.depth <= max_depth,
        __import__("seismoai.geography", fromlist=["longitude_condition"]).longitude_condition(west, east),
        EarthquakeEvent.latitude >= south,
        EarthquakeEvent.latitude <= north,
        EarthquakeEvent.event_type == "earthquake",
    ]
    if provider:
        conditions.append(EarthquakeEvent.source == provider)
    if review_status:
        conditions.append(EarthquakeEvent.status == review_status)
    if start:
        conditions.append(EarthquakeEvent.time >= naive(start))
    if end:
        conditions.append(EarthquakeEvent.time < naive(end))
    with session() as db:
        total = db.scalar(select(func.count()).select_from(EarthquakeEvent).where(*conditions))
        rows = db.scalars(
            select(EarthquakeEvent)
            .where(*conditions)
            .order_by(EarthquakeEvent.time.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    return {"items": [event_json(e) for e in rows], "total": total, "limit": limit, "offset": offset}


@app.get("/api/earthquakes/latest")
def latest_events(limit: int = Query(20, ge=1, le=100)):
    return earthquakes(
        limit=limit,
        offset=0,
        min_magnitude=4,
        max_magnitude=10,
        min_depth=0,
        max_depth=1000,
        west=-180,
        east=180,
        south=-90,
        north=90,
    )


@app.get("/api/earthquakes/nearby")
def nearby(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(100, gt=0, le=500),
    days: int = Query(30, ge=1, le=365),
):
    from .location import analyze

    result = analyze(latitude, longitude, radius_km)
    cutoff = utcnow() - timedelta(days=days)
    events = [
        e
        for e in result["events"]
        if naive(datetime.fromisoformat(e["time"].replace("Z", "+00:00"))) >= cutoff
    ]
    return {
        "items": events,
        "total": len(events),
        "limit": 100,
        "limitations": "Latest 100 radius observations, not unlimited total",
    }


@app.get("/api/earthquakes/{event_id}")
def earthquake(event_id: str):
    with session() as db:
        event = db.get(EarthquakeEvent, event_id)
    if not event:
        raise HTTPException(404, "Earthquake not found")
    return event_json(event)


@app.get("/api/earthquakes/{event_id}/products")
def event_products(event_id: str):
    earthquake(event_id)  # Only events already present in the real local catalog.
    from .event_products import intelligence

    try:
        return intelligence(event_id)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.get("/api/earthquakes/{event_id}/revisions")
def event_revisions(event_id: str):
    earthquake(event_id)
    from .event_products import revisions

    return revisions(event_id)


@app.get("/api/earthquakes/{event_id}/geography")
def event_geography(
    event_id: str,
    latitude: float | None = Query(None, ge=-90, le=90),
    longitude: float | None = Query(None, ge=-180, le=180),
):
    from .geology import G, proximity

    event = earthquake(event_id)
    point = (event["latitude"], event["longitude"])
    if (latitude is None) != (longitude is None):
        raise HTTPException(422, "Provide both reference coordinates")
    distance = G.Inverse(latitude, longitude, *point)["s12"] / 1000 if latitude is not None else None
    path = ROOT / "data/processed/geology/reference-places.json"
    places = []
    if path.exists():
        for p in json.loads(path.read_text()):
            if abs(p["latitude"] - point[0]) <= 2 and abs(p["longitude"] - point[1]) <= 3:
                d = G.Inverse(*point, p["latitude"], p["longitude"])["s12"] / 1000
                if d <= 200:
                    places.append(p | {"distance_km": d})
    places.sort(key=lambda p: p["distance_km"])
    return {
        "faults": proximity(*point, limit=3)["items"],
        "reference_distance_km": distance,
        "nearby_places": places[:5],
        "limitations": "Natural Earth reference settlements within 200 km, not a complete city inventory. Fault and place proximity is not causative attribution, shaking or damage. No focal mechanism or slab-depth model ingested.",
    }


@app.get("/api/regions")
def regions():
    return {
        "items": [
            {"id": "philippines", "name": "Philippines research region", "bounds": CONFIG["bounds"]},
            {"id": "mindanao", "name": "Mindanao", "bounds": [121, 4, 128, 10]},
            {"id": "davao", "name": "Davao Region & offshore", "bounds": [124, 5, 128, 9]},
        ],
        "note": "Research rectangles, not political or maritime boundaries",
    }


@app.get("/api/regions/{region_id}/statistics")
def region_statistics(region_id: str):
    region = next((r for r in regions()["items"] if r["id"] == region_id), None)
    if not region:
        raise HTTPException(404, "Region not found")
    w, s, e, n = region["bounds"]
    with session() as db:
        base = [
            EarthquakeEvent.longitude.between(w, e),
            EarthquakeEvent.latitude.between(s, n),
            EarthquakeEvent.event_type == "earthquake",
        ]
        counts = {
            str(days): db.scalar(
                select(func.count())
                .select_from(EarthquakeEvent)
                .where(*base, EarthquakeEvent.time >= utcnow() - timedelta(days=days))
            )
            for days in (1, 7, 30)
        }
        largest = db.scalar(
            select(EarthquakeEvent)
            .where(*base, EarthquakeEvent.time >= utcnow() - timedelta(days=30))
            .order_by(EarthquakeEvent.magnitude.desc())
            .limit(1)
        )
    return {
        "counts": counts,
        "largest_30d": event_json(largest) if largest else None,
        "minimum_download_magnitude": CONFIG["download_min_magnitude"],
    }


@app.get("/api/forecasts/latest")
def latest_forecast():
    with session() as db:
        row = db.scalar(select(Forecast).order_by(Forecast.issued_at.desc()).limit(1))
    return (
        row.payload
        if row
        else {
            "available": False,
            "reason": "No archived experimental forecast. Run make forecast after training.",
        }
    )


@app.get("/api/forecasts/history")
@app.get("/api/forecasts")
def forecast_history(limit: int = Query(30, ge=1, le=100)):
    with session() as db:
        rows = db.scalars(select(Forecast).order_by(Forecast.issued_at.desc()).limit(limit)).all()
    return {"items": [{k: v for k, v in row.payload.items() if k != "cells"} for row in rows]}


@app.get("/api/forecasts/journal")
def forecast_journal():
    from .journal import report

    return report()


@app.get("/api/forecasts/{forecast_id}")
def forecast_detail(forecast_id: str):
    with session() as db:
        row = db.get(Forecast, forecast_id)
    if not row:
        raise HTTPException(404, "Forecast not found")
    return row.payload


@app.get("/api/models/comparison")
def comparison():
    pointer = ROOT / "artifacts/models/active.json"
    if pointer.exists():
        version = json.loads(pointer.read_text())["version"]
        with session() as db:
            active = db.get(ModelVersion, version)
        if active:
            return active.report
    report = read_report("latest-training.json")
    return report or {"available": False, "reason": "No real training results"}


@app.get("/api/models")
def models():
    report = comparison()
    return {
        "items": [
            {
                "id": name,
                "version": report["version"],
                "metrics": metric,
                "selected": name == report["selected_model"],
            }
            for name, metric in report.get("test_results", {}).items()
        ],
        "deferred": [
            "Full spatial ETAS",
            "XGBoost",
            "LightGBM",
            "Autoencoder",
            "pyCSEP official test integration",
        ],
    }


@app.get("/api/models/{model_id}/metrics")
def model_metrics(model_id: str):
    report = comparison()
    if model_id not in report.get("test_results", {}):
        raise HTTPException(404, "Model not trained")
    return report["test_results"][model_id]


@app.get("/api/experiments")
def experiments():
    with session() as db:
        rows = db.scalars(select(ModelVersion).order_by(ModelVersion.created_at.desc()).limit(50)).all()
    return {
        "items": [
            {
                "version": r.id,
                "created_at": r.created_at.isoformat() + "Z",
                "selected_model": r.report["selected_model"],
                "total_seconds": r.report["total_seconds"],
            }
            for r in rows
        ],
        "walk_forward": read_report("walk-forward.json"),
    }


@app.get("/api/experiments/{version}")
def experiment_detail(version: str):
    with session() as db:
        run = db.get(ModelVersion, version)
    if not run:
        raise HTTPException(404, "Experiment not found")
    return run.report


@app.get("/api/training/status")
def training_status():
    return {
        "jobs": list(jobs.values())[-20:],
        "latest": {
            k: v
            for k, v in comparison().items()
            if k in ("version", "created_at", "selected_model", "training", "total_seconds")
        },
    }


@app.get("/api/data/sources")
def sources():
    return {
        "items": [
            {
                "id": "usgs",
                "name": "USGS ComCat",
                "url": "https://earthquake.usgs.gov/fdsnws/event/1/",
                "status": "configured",
                "license": "USGS public domain; inspect contributing-network terms",
            },
            {
                "id": "phivolcs",
                "name": "PHIVOLCS bulletins",
                "url": "https://earthquake.phivolcs.dost.gov.ph/",
                "status": "reference_only",
                "reason": "No documented API or explicit automated reuse permission verified; no scraper enabled",
            },
            {
                "id": "usgs_products",
                "name": "USGS ComCat scientific product metadata",
                "url": "https://earthquake.usgs.gov/data/products/",
                "status": "bounded_on_demand",
                "license": "USGS-authored metadata public domain; named contributor rights/credits retained",
                "reason": "Only known catalog events; cached immutable metadata snapshots, no automatic product-file downloads",
            },
            {
                "id": "earthscope",
                "name": "EarthScope stations",
                "url": "https://service.earthscope.org/fdsnws/station/1/",
                "status": "optional",
            },
            {
                "id": "gem",
                "name": "GEM Global Active Faults",
                "url": "https://github.com/GEMScienceTools/gem-global-active-faults",
                "status": "ingested_reference"
                if (ROOT / "data/processed/geology/gem-faults.geojson").exists()
                else "not_ingested",
                "license": "CC BY-SA 4.0; global harmonized inventory and separate Philippines constituent",
            },
            {
                "id": "pb2002",
                "name": "PB2002 tectonic plate boundaries",
                "url": "https://github.com/fraxen/tectonicplates",
                "status": "ingested_reference"
                if (ROOT / "data/processed/geology/plate-boundaries.geojson").exists()
                else "not_ingested",
                "license": "Open Data Commons Attribution 1.0; Bird (2003) / Ahlenius, Nordpil",
            },
        ]
    }


@app.get("/api/data/status")
def data_status():
    with session() as db:
        total = db.scalar(select(func.count()).select_from(EarthquakeEvent))
        revisions = db.scalar(
            select(func.count()).select_from(
                __import__("seismoai.db", fromlist=["SourceRecord"]).SourceRecord
            )
        )
        last = db.scalar(select(IngestionJob).order_by(IngestionJob.started_at.desc()).limit(1))
    quality = read_report("data-quality.json")
    return {
        "global_monitoring": read_report("global-sync.json"),
        "records": total,
        "synchronization_fresh": bool(
            last
            and last.status == "completed"
            and last.finished_at
            and (utcnow() - last.finished_at).total_seconds() <= 600
        ),
        "source_records": revisions,
        "additional_revisions": max(0, revisions - total),
        "quality": quality,
        "last_job": {
            "status": last.status,
            "details": last.details,
            "finished_at": last.finished_at.isoformat() + "Z" if last.finished_at else None,
        }
        if last
        else None,
        "manifest_count": len(list((ROOT / "data/manifests").glob("usgs-*.json"))),
        "admin_enabled": len(os.getenv("SEISMOAI_ADMIN_TOKEN", "")) >= 24,
    }


@app.get("/api/data/datasets")
def datasets():
    import json

    records = []
    manifest_root = ROOT / "data/manifests"
    for path in [*manifest_root.glob("*.json"), *(manifest_root / "event-products").glob("*.json")]:
        try:
            record = json.loads(path.read_text())
            if not isinstance(record, dict) or not record.get("provider"):
                continue
            records.append(
                {
                    "name": str(path.relative_to(manifest_root)),
                    "provider": record.get("provider", "Unknown"),
                    "records": record.get("record_count", record.get("records")),
                    "downloaded_at": record.get("downloaded_at") or "",
                    "sha256": record.get("checksum_sha256")
                    or record.get("raw_sha256")
                    or record.get("sha256", ""),
                    "format": record.get("format", "JSON"),
                    "source_url": record.get("source_url"),
                    "covered_time": record.get("covered_time"),
                    "license": record.get("license"),
                }
            )
        except (ValueError, OSError):
            continue
    return {"items": sorted(records, key=lambda r: r["downloaded_at"], reverse=True)[:50]}


@app.get("/api/system/status")
def system_status():
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(ROOT)
    worker = read_report("scheduler.json") or {"status": "not_running"}
    if worker.get("status") == "running" and worker.get("heartbeat"):
        heartbeat = datetime.fromisoformat(worker["heartbeat"].replace("Z", "+00:00"))
        if (utcnow() - naive(heartbeat)).total_seconds() > 120:
            worker = worker | {
                "status": "heartbeat_overdue",
                "reason": "Worker may be stopped or busy; inspect saved job progress.",
            }
    return {
        "cpu_threads": psutil.cpu_count(),
        "resource_limits": __import__("seismoai.resources", fromlist=["snapshot"]).snapshot(),
        "memory_total_gb": memory.total / 1024**3,
        "memory_available_gb": memory.available / 1024**3,
        "process_memory_mb": psutil.Process().memory_info().rss / 1024**2,
        "disk_free_gb": disk.free / 1024**3,
        "storage_bytes": {
            name: sum(p.stat().st_size for p in (ROOT / path).rglob("*") if p.is_file())
            for name, path in [
                ("models", "artifacts/models"),
                ("raw", "data/raw"),
                ("processed", "data/processed"),
            ]
        },
        "training_device": "CPU",
        "database": "SQLite"
        if str(__import__("seismoai.config", fromlist=["DATABASE_URL"]).DATABASE_URL).startswith("sqlite")
        else "PostgreSQL",
        "scheduler": worker,
        "notifications_enabled": False,
        "time": utcnow().isoformat() + "Z",
    }


@app.get("/api/analysis")
def analysis(
    start: datetime | None = None,
    end: datetime | None = None,
    west: float = Query(116, ge=-180, le=180),
    east: float = Query(128, ge=-180, le=180),
    south: float = Query(4, ge=-90, le=90),
    north: float = Query(22, ge=-90, le=90),
):
    if west >= east or south >= north or (start and end and naive(start) >= naive(end)):
        raise HTTPException(422, "Invalid geographic or chronological bounds")
    return cached_analysis(
        int(time.time() // 300),
        (west, south, east, north),
        naive(start).isoformat() if start else None,
        naive(end).isoformat() if end else None,
    )


@lru_cache(maxsize=16)
def cached_analysis(_bucket, bounds=(116, 4, 128, 22), start=None, end=None):
    return historical_analysis(bounds, start, end)


@app.get("/api/clusters")
def cluster_analysis():
    return clusters()


@app.get("/api/anomalies")
def anomaly_analysis():
    return anomalies()


@app.get("/api/aftershocks")
def aftershock_analysis(
    event_id: str | None = None,
    horizon: int = Query(7, ge=1, le=30),
    threshold: float = Query(4.5, ge=4.5, le=7),
):
    return cached_aftershocks(int(time.time() // 300), event_id, horizon, threshold)


@lru_cache(maxsize=8)
def cached_aftershocks(_bucket, event_id, horizon, threshold):
    return aftershocks(event_id, horizon, threshold)


@app.get("/api/global/status")
def global_status():
    with session() as db:
        coverage = db.execute(
            select(func.count(), func.min(EarthquakeEvent.time), func.max(EarthquakeEvent.time))
        ).one()
    sync = ROOT / "artifacts/reports/global-sync.json"
    history = list((ROOT / "data/manifests").glob("global-history-*.json"))
    monitoring = json.loads(sync.read_text()) if sync.exists() else {"status": "not_initialized"}
    stamp = monitoring.get("finished_at")
    if stamp:
        age = (utcnow() - datetime.fromisoformat(stamp.rstrip("Z"))).total_seconds()
        monitoring = monitoring | {
            "age_seconds": age,
            "status": "recent_snapshot" if age <= 600 else "stale_snapshot",
        }
    return {
        "records": coverage[0],
        "origin_coverage": [str(coverage[1]), str(coverage[2])],
        "monitoring": monitoring,
        "historical_downloads": [json.loads(p.read_text()) for p in history],
        "forecast_regions": [
            {
                "id": "philippines",
                "status": "experimentally_evaluated_forecast_available",
                "limitations": "M4.5+, seven-day, 3-degree research cells only; retrospective evidence; no demonstrated prospective skill",
            },
            {
                "id": "global",
                "status": "insufficient_forecast_evidence",
                "limitations": "Worldwide monitoring does not establish worldwide forecasting skill",
            },
        ],
    }


@app.get("/api/global/faults")
def global_faults(
    west: float = Query(-180, ge=-180, le=180),
    south: float = Query(-90, ge=-90, le=90),
    east: float = Query(180, ge=-180, le=180),
    north: float = Query(90, ge=-90, le=90),
    limit: int = Query(12000, ge=1, le=15000),
    catalog: str | None = None,
    detailed: bool = False,
    include_related: bool = False,
):
    if west == east or south >= north:
        raise HTTPException(422, "Invalid geographic extent")
    from .global_geology import query

    return query(
        (west, south, east, north), catalog, limit, simplified=not detailed, include_related=include_related
    )


@app.get("/api/global/faults/coverage")
def global_fault_coverage():
    from .fault_coverage import coverage

    return coverage()


@app.get("/api/geology/efsm20/status")
def efsm20_status():
    from .efsm20 import status

    return status()


@app.get("/api/geology/efsm20")
def efsm20_models(
    west: float = Query(-180, ge=-180, le=180),
    south: float = Query(-90, ge=-90, le=90),
    east: float = Query(180, ge=-180, le=180),
    north: float = Query(90, ge=-90, le=90),
):
    if west == east or south >= north:
        raise HTTPException(422, "Invalid geographic extent")
    from .efsm20 import query

    return query((west, south, east, north))


@app.get("/api/global/faults/proximity")
def global_fault_proximity(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    limit: int = Query(5, ge=1, le=10),
):
    from .global_geology import proximity

    return proximity(latitude, longitude, limit)


@app.get("/api/geography/{name}")
def geographic_context(name: str):
    if name not in ("countries", "plates"):
        raise HTTPException(404, "Unknown context layer")
    from .geography import context

    return context(name)


@app.get("/api/countries/{code}/intelligence")
def country_intelligence(code: str, days: int = Query(30, ge=1, le=365)):
    from .geography import country

    return country(code, days)


@app.get("/api/catalog/quality")
def catalog_quality(
    west: float = Query(-180, ge=-180, le=180),
    south: float = Query(-90, ge=-90, le=90),
    east: float = Query(180, ge=-180, le=180),
    north: float = Query(90, ge=-90, le=90),
    days: int = Query(365, ge=1, le=36525),
):
    from .geography import quality

    return quality((west, south, east, north), days)


@app.get("/api/analysis/cross-section")
def cross_section(
    start_latitude: float = Query(..., ge=-90, le=90),
    start_longitude: float = Query(..., ge=-180, le=180),
    end_latitude: float = Query(..., ge=-90, le=90),
    end_longitude: float = Query(..., ge=-180, le=180),
    width_km: float = Query(50, ge=1, le=250),
    minimum: float = Query(4.5, ge=0, le=9),
    days: int = Query(3650, ge=1, le=36525),
):
    from .geography import cross_section

    return cross_section(
        [start_longitude, start_latitude], [end_longitude, end_latitude], width_km, minimum, days
    )


@app.get("/api/intelligence/overview")
def overview_intelligence(
    west: float = Query(116, ge=-180, le=180),
    south: float = Query(4, ge=-90, le=90),
    east: float = Query(128, ge=-180, le=180),
    north: float = Query(22, ge=-90, le=90),
    days: int = Query(7, ge=1, le=30),
):
    if west >= east or south >= north:
        raise HTTPException(422, "Invalid research bounds")
    from .intelligence import overview

    return overview((west, south, east, north), days)


@app.get("/api/faults")
def faults():
    from .geology import layer

    return layer("gem-faults")


@app.get("/api/geology/{name}/license")
def geology_license(name: str):
    if name not in ("gem-faults", "plate-boundaries"):
        raise HTTPException(404, "Unknown geological dataset")
    path = ROOT / f"data/processed/geology/{name}-LICENSE.txt"
    if not path.exists():
        raise HTTPException(404, "License not acquired")
    return Response(path.read_text(), media_type="text/plain")


@app.get("/api/tectonics")
def tectonics():
    from .geology import layer

    return layer("plate-boundaries")


@app.get("/api/faults/proximity")
def fault_proximity(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    limit: int = Query(5, ge=1, le=10),
):
    from .geology import proximity

    return proximity(latitude, longitude, limit)


@app.get("/api/faults/{identifier}/distance")
def selected_fault_distance(
    identifier: str,
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
):
    from .geology import LIMITATION, nearest_on_segments, segments

    try:
        distance, point = nearest_on_segments(latitude, longitude, segments(identifier))
        return {"distance_km": distance, "nearest_point": point, "limitations": LIMITATION}
    except ValueError as error:
        raise HTTPException(404, str(error)) from error


@app.get("/api/faults/{identifier}/band")
def fault_band(identifier: str, distance_km: float = Query(5, ge=0.1, le=50)):
    from .geology import band

    try:
        return band(identifier, distance_km)
    except ValueError as error:
        raise HTTPException(404, str(error)) from error


@app.get("/api/faults/{identifier}")
def fault_details(identifier: str):
    from .geology import fault_context

    try:
        return fault_context(identifier)
    except ValueError as error:
        raise HTTPException(404, str(error)) from error


@app.get("/api/stations")
def stations():
    import json

    path = ROOT / "data/processed/stations.geojson"
    return (
        json.loads(path.read_text())
        if path.exists()
        else {
            "type": "FeatureCollection",
            "features": [],
            "available": False,
            "reason": "Optional station catalog not downloaded",
        }
    )


@app.get("/api/prospective")
def prospective():
    with session() as db:
        rows = db.scalars(select(ProspectiveResult)).all()
    return {
        "items": [r.result for r in rows],
        "status": "insufficient_evidence",
        "reason": "Prospective skill requires many completed, disjoint windows and observed events.",
    }


@app.get("/api/export/earthquakes.csv")
def export():
    result = earthquakes(
        limit=5000,
        offset=0,
        min_magnitude=4,
        max_magnitude=10,
        min_depth=0,
        max_depth=1000,
        west=115,
        east=129,
        south=3,
        north=23,
    )
    output = io.StringIO()
    fields = [
        "id",
        "time",
        "latitude",
        "longitude",
        "depth",
        "magnitude",
        "magnitude_type",
        "place",
        "source",
        "url",
    ]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in result["items"]:
        writer.writerow(
            {
                k: ("'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v)
                for k, v in row.items()
            }
        )
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="seismoai-earthquakes-latest-5000.csv"'},
    )


@app.post("/api/admin/data/sync", dependencies=[Depends(admin)])
def sync_data():
    return submit("sync")


@app.post("/api/admin/training/start", dependencies=[Depends(admin)])
def start_training():
    return submit("train")


@app.post("/api/admin/backtesting/start", dependencies=[Depends(admin)])
def start_backtest():
    return submit("backtest")


@app.post("/api/admin/forecasts/issue", dependencies=[Depends(admin)])
def start_forecast():
    return submit("forecast")


@app.get("/api/competition")
def prospective_competition():
    from .competition import status

    return status()


@app.get("/api/assistant")
def research_assistant(question: str = Query(..., min_length=3, max_length=500)):
    from .assistant import answer

    return answer(question)


@app.get("/api/analysis/distance")
def geographic_distance(
    a_lat: float = Query(..., ge=-90, le=90),
    a_lon: float = Query(..., ge=-180, le=180),
    b_lat: float = Query(..., ge=-90, le=90),
    b_lon: float = Query(..., ge=-180, le=180),
):
    from .geography import geodesic_line

    return geodesic_line([a_lon, a_lat], [b_lon, b_lat])
