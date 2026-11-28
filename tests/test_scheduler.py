"""Exercise scheduler time and dispatch without running any scientific/data jobs."""

import json
import signal
from collections import Counter
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from seismoai import durable, scheduler


@pytest.fixture
def simulate_scheduler(monkeypatch, tmp_path):
    monkeypatch.delenv("SEISMOAI_SYNC_SECONDS", raising=False)

    def simulate(*, stop_after, step=1, stop_signal=signal.SIGTERM, fail_once=None):
        clock = SimpleNamespace(elapsed=0)
        start = datetime(2026, 1, 1)
        handlers, calls, reports = {}, [], []
        path = tmp_path / "artifacts/reports/scheduler.json"

        def sleep(seconds):
            assert seconds == 1
            clock.elapsed += step
            if clock.elapsed >= stop_after:
                handlers[stop_signal](stop_signal, None)

        def dispatch(action):
            calls.append((clock.elapsed, action))
            if action == fail_once and sum(name == action for _, name in calls) == 1:
                raise ValueError("Synthetic transient job failure")
            return {"action": action}

        def persist(destination, state):
            assert destination == path
            durable.write_json(destination, state)
            reports.append((clock.elapsed, json.loads(path.read_text())))

        monkeypatch.setattr(scheduler, "ROOT", tmp_path)
        monkeypatch.setattr(
            scheduler, "time", SimpleNamespace(monotonic=lambda: 1000 + clock.elapsed, sleep=sleep)
        )
        monkeypatch.setattr(
            scheduler,
            "signal",
            SimpleNamespace(SIGTERM=signal.SIGTERM, SIGINT=signal.SIGINT, signal=handlers.__setitem__),
        )
        monkeypatch.setattr(scheduler, "utcnow", lambda: start + timedelta(seconds=clock.elapsed))
        monkeypatch.setattr(scheduler, "run_action", dispatch)
        monkeypatch.setattr(scheduler, "write_json", persist)
        scheduler.run()
        return SimpleNamespace(calls=calls, reports=reports, state=json.loads(path.read_text()), path=path)

    return simulate


def test_scheduler_never_trains_over_four_simulated_weeks(simulate_scheduler):
    # Hourly clock jumps also exercise overdue-job handling: one dispatch, no catch-up burst.
    result = simulate_scheduler(stop_after=28 * 86400 + 3600, step=3600)
    assert Counter(action for _, action in result.calls) == {
        "sync": 672,
        "competition": 672,
        "forecast": 28,
        "evaluate": 28,
    }
    assert result.state["periods_seconds"] == {
        "sync": 300,
        "forecast": 86400,
        "competition": 3600,
        "evaluate": 86400,
    }
    assert all("train" not in state["jobs"] for _, state in result.reports)
    assert result.state["status"] == "stopped"


@pytest.mark.parametrize("stop_signal", [signal.SIGTERM, signal.SIGINT])
def test_scheduler_saves_heartbeats_and_stops_on_signals(simulate_scheduler, stop_signal):
    result = simulate_scheduler(stop_after=61, stop_signal=stop_signal)
    assert result.calls == [(60, "sync"), (60, "evaluate")]
    assert [elapsed for elapsed, _ in result.reports if elapsed < 60] == [0, 30]
    assert result.reports[0][1]["status"] == "running"
    assert result.state["status"] == "stopped"
    assert result.state["heartbeat"] == "2026-01-01T00:01:00Z"
    assert result.state["jobs"]["sync"]["status"] == "completed"
    assert result.state["jobs"]["evaluate"]["status"] == "completed"
    for _, state in result.reports:
        assert state["automatic_training"]["enabled"] is False
        assert "review" in state["automatic_training"]["reason"]
        assert "manual" in state["automatic_training"]["reason"]
    assert not list(result.path.parent.glob("*.partial"))


def test_scheduler_retries_failed_action_without_stopping_others(simulate_scheduler, monkeypatch):
    monkeypatch.setenv("SEISMOAI_SYNC_SECONDS", "0")
    result = simulate_scheduler(stop_after=181, fail_once="sync")
    assert result.calls == [(60, "sync"), (60, "evaluate"), (120, "sync"), (180, "sync")]
    failure = next(state["jobs"]["sync"] for _, state in result.reports if "sync" in state["jobs"])
    assert failure["status"] == "failed"
    assert failure["error"] == "Synthetic transient job failure"
    assert result.state["periods_seconds"]["sync"] == 60
    assert result.state["jobs"]["sync"]["status"] == "completed"
    assert result.state["jobs"]["evaluate"]["status"] == "completed"
    assert result.state["status"] == "stopped"
