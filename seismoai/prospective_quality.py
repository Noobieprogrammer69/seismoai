"""Acquisition freshness/scope gate; does not certify scientific catalog completeness."""

import json
from datetime import datetime, timedelta

from sqlalchemy import select

from .config import ROOT, utcnow
from .db import CompetitionForecast, IngestionJob, session


def supported(job, configuration, now, generated_at, window_start):
    if (
        not job
        or job.status != "completed"
        or not job.finished_at
        or job.finished_at < now - timedelta(minutes=15)
    ):
        return False
    d = job.details
    q = d.get("query", {})
    try:
        if (
            datetime.fromisoformat(d["end"]) < now - timedelta(minutes=15)
            or datetime.fromisoformat(d["start"]) > window_start
        ):
            return False
        if datetime.fromisoformat(generated_at.rstrip("Z")) < job.started_at:
            return False
        w, s, e, n = configuration["bounds"]
        return (
            d.get("provider") == "USGS"
            and q["minlongitude"] <= w
            and q["maxlongitude"] >= e
            and q["minlatitude"] <= s
            and q["maxlatitude"] >= n
            and q["minmagnitude"] <= configuration["threshold"]
        )
    except (KeyError, TypeError, ValueError):
        return False


def evaluate_checked():
    from .competition import active_protocol, evaluate

    protocol = active_protocol()
    now = utcnow()
    with session() as db:
        windows = db.scalars(
            select(CompetitionForecast).where(
                CompetitionForecast.protocol_id == protocol["id"],
                CompetitionForecast.expires_at < now - timedelta(days=protocol["verification_delay_days"]),
            )
        ).all()
        job = db.scalar(
            select(IngestionJob)
            .where(IngestionJob.status == "completed")
            .order_by(IngestionJob.finished_at.desc())
            .limit(1)
        )
    if not windows:
        return evaluate()
    quality_path = ROOT / "artifacts/reports/data-quality.json"
    quality = json.loads(quality_path.read_text()) if quality_path.exists() else {}
    if not supported(
        job,
        protocol["configuration"],
        now,
        quality.get("generated_at", ""),
        min(w.valid_from for w in windows),
    ):
        return {
            "status": "awaiting_synchronized_catalog",
            "evaluated": [],
            "reason": "Require a successful regional USGS synchronization within 15 minutes, matching geographic/magnitude/time coverage and its processed export. This is a freshness gate, not completeness certification.",
        }
    return evaluate()
