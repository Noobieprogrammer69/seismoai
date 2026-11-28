"""Application-level resource gates. Never changes operating-system configuration."""

import os
from contextlib import contextmanager
from pathlib import Path

import psutil

from .config import ROOT


def snapshot():
    memory, swap = psutil.virtual_memory(), psutil.swap_memory()
    result = {
        "available_mb": round(memory.available / 1048576),
        "total_mb": round(memory.total / 1048576),
        "swap_used_mb": round(swap.used / 1048576),
        "process_rss_mb": round(psutil.Process().memory_info().rss / 1048576),
        "disk_free_gb": round(psutil.disk_usage(ROOT).free / 1073741824, 2),
        "cpu_threads_limit": min(2, os.cpu_count() or 1),
    }
    limit, current = Path("/sys/fs/cgroup/memory.max"), Path("/sys/fs/cgroup/memory.current")
    if limit.exists() and current.exists() and limit.read_text().strip() != "max":
        result["container_available_mb"] = round(
            (int(limit.read_text()) - int(current.read_text())) / 1048576
        )
    return result


def check():
    state = snapshot()
    minimum = int(os.getenv("SEISMOAI_MIN_AVAILABLE_MB", "900"))
    available = min(state["available_mb"], state.get("container_available_mb", state["available_mb"]))
    if (
        available < minimum
        or state["process_rss_mb"] > int(os.getenv("SEISMOAI_MAX_RSS_MB", "1200"))
        or state["disk_free_gb"] < 1
    ):
        raise ValueError(
            f"Resource limit: {state}. Keep checkpoints, close other workloads and resume later."
        )
    return state


@contextmanager
def execution_guard(command):
    mutating = {
        "sync",
        "global-sync",
        "global-history",
        "competition-register",
        "competition-issue",
        "competition-evaluate",
        "import",
        "features",
        "train",
        "backtest",
        "forecast",
        "evaluate",
        "bootstrap",
        "rollback",
        "backup",
        "stations",
        "research-v2",
    }
    if command not in mutating:
        yield
        return
    from .jobs import exclusive_job

    with exclusive_job():
        if command in {"features", "train", "backtest", "bootstrap", "research-v2"}:
            check()
        yield
