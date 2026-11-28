"""Local monitoring/inference worker. Model fitting requires separate reviewed manual research."""

import logging
import os
import signal
import time

from .config import ROOT, utcnow
from .durable import write_json
from .jobs import run_action

LOG = logging.getLogger(__name__)


def run():
    running = True

    def stop(_signum, _frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    state_file = ROOT / "artifacts/reports/scheduler.json"
    periods = {
        "sync": max(60, int(os.getenv("SEISMOAI_SYNC_SECONDS", "300"))),
        "forecast": 86400,
        "competition": 3600,
        "evaluate": 86400,
    }
    next_due = {
        name: time.monotonic() + (60 if name in {"sync", "evaluate"} else seconds)
        for name, seconds in periods.items()
    }
    state = {
        "status": "running",
        "pid": os.getpid(),
        "started_at": utcnow().isoformat() + "Z",
        "periods_seconds": periods,
        "automatic_training": {
            "enabled": False,
            "reason": "Model fitting and promotion require separate reviewed manual research.",
        },
        "jobs": {},
    }
    last_saved = 0.0
    try:
        while running:
            state["heartbeat"] = utcnow().isoformat() + "Z"
            for name, due in next_due.items():
                if time.monotonic() < due:
                    continue
                try:
                    # Only periodic monitoring/inference actions share the worker's job lock.
                    result = run_action(name)
                    state["jobs"][name] = {
                        "status": "completed",
                        "finished_at": utcnow().isoformat() + "Z",
                        "summary": str(result)[:1000],
                    }
                except Exception as exc:
                    LOG.exception("Scheduled task failed: %s", name)
                    state["jobs"][name] = {
                        "status": "failed",
                        "finished_at": utcnow().isoformat() + "Z",
                        "error": str(exc),
                    }
                next_due[name] = time.monotonic() + periods[name]
                write_json(state_file, state)
                last_saved = time.monotonic()
            if time.monotonic() - last_saved >= 30:
                write_json(state_file, state)
                last_saved = time.monotonic()
            time.sleep(1)
    finally:
        state["status"] = "stopped"
        write_json(state_file, state)
