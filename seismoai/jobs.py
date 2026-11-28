import fcntl
import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from .config import ROOT, utcnow
from .durable import write_json

executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="seismoai-job")
jobs = {}
mutex = threading.Lock()


@contextmanager
def exclusive_job():
    path = ROOT / "artifacts/.worker.lock"
    with path.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Another expensive job is running") from exc
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def run_action(action):
    with exclusive_job():
        if action in {"train", "backtest"}:
            from .resources import check

            check()
        if action == "sync":
            from .ingestion import USGSClient

            client = USGSClient()
            try:
                regional = client.sync()
                from .global_catalog import sync_global

                return {"regional": regional, "global": sync_global()}
            finally:
                client.close()
        if action == "train":
            from .features import build_features
            from .forecasting import issue_forecast
            from .training import train

            build_features()
            report = train()
            issue_forecast()
            return {"version": report["version"], "selected_model": report["selected_model"]}
        if action == "backtest":
            from .training import walk_forward

            return walk_forward()
        if action == "competition":
            from .competition import active_protocol, issue
            from .prospective_quality import evaluate_checked

            try:
                active_protocol()
            except ValueError:
                return {"status": "not_registered"}
            return {"issuance": issue(), "verification": evaluate_checked()}
        if action == "forecast":
            from .forecasting import issue_forecast

            return {"id": issue_forecast()["id"]}
        if action == "evaluate":
            from .forecasting import evaluate_expired

            return evaluate_expired()
        raise ValueError("Unsupported action")


def persist(job):
    write_json(ROOT / "artifacts/reports" / f"job-{job['id']}.json", job)


def recover_interrupted():
    """Recover job history; never silently restart an expensive training experiment."""
    try:
        with exclusive_job():
            from sqlalchemy import select

            from .db import IngestionJob, session

            with session() as db:
                for ingestion in db.scalars(select(IngestionJob).where(IngestionJob.status == "running")):
                    ingestion.status = "interrupted"
                    ingestion.finished_at = utcnow()
                    ingestion.details = ingestion.details | {
                        "recovery": "Process stopped; local raw files/checkpoints retained. Next incremental sync resumes from last successful update."
                    }
            for path in (ROOT / "artifacts/reports").glob("job-*.json"):
                try:
                    job = json.loads(path.read_text())
                    if job.get("status") in {"running", "queued"}:
                        job.update(
                            status="interrupted",
                            error="Process stopped before completion. Resume saved training version or rerun idempotent data sync.",
                            recovered_at=utcnow().isoformat() + "Z",
                        )
                        persist(job)
                    jobs[job["id"]] = job
                except (ValueError, KeyError, OSError):
                    continue
    except ValueError:
        # Another process owns the live task; it is not an interrupted job.
        pass


def submit(action):
    with mutex:
        if any(j["status"] in ("queued", "running") for j in jobs.values()):
            raise ValueError("A background job is already queued or running")
        job_id = uuid.uuid4().hex
        jobs[job_id] = {
            "id": job_id,
            "action": action,
            "status": "queued",
            "started_at": utcnow().isoformat() + "Z",
        }
        persist(jobs[job_id])

    def task():
        jobs[job_id]["status"] = "running"
        persist(jobs[job_id])
        try:
            result = run_action(action)
            jobs[job_id].update(status="completed", result=result)
        except Exception as exc:
            jobs[job_id].update(status="failed", error=str(exc))
        jobs[job_id]["finished_at"] = utcnow().isoformat() + "Z"
        persist(jobs[job_id])

    executor.submit(task)
    return jobs[job_id]
