"""Independent local coordination checks; all tasks, paths and processes are test fixtures."""

import json
import multiprocessing
import os
import signal
import sqlite3
from types import SimpleNamespace

import pytest

from scripts import configure_office, office, team


@pytest.fixture
def board(tmp_path, monkeypatch):
    monkeypatch.setattr(team, "ROOT", tmp_path)
    policy = tmp_path / "configs/agent-office/policy.json"
    policy.parent.mkdir(parents=True)
    policy.write_text(json.dumps({"max_active_tasks": 4}))
    return team.Board(tmp_path / "private/board.sqlite3")


def task(identifier="TEST-001", agent="core", scope=None, **extra):
    return {
        "id": identifier,
        "title": "SYNTHETIC local task fixture",
        "description": "Test only; no scientific observations or agent activity",
        "agent": agent,
        "priority": 1,
        "status": "Ready",
        "dependencies": [],
        "scope": scope or ["src/example.py"],
        "acceptance": ["Test fixture"],
        "documentation": [],
        "tests": ["isolated fixture"],
        "limitations": [],
    } | extra


def handoff(board, identifier="TEST-001", agent="core", **extra):
    board.add(task(identifier, agent, **extra))
    board.claim(identifier, agent)
    board.update(identifier, agent, "In progress", "SYNTHETIC test implementation")
    board.update(identifier, agent, "Under review", "SYNTHETIC test handoff")


def evidence(text="SYNTHETIC independent test evidence"):
    path = team.ROOT / "docs/review.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return str(path.relative_to(team.ROOT))


def claim_worker(path, root, identifier, actor, ready, output):
    """Separate OS process and SQLite connection, synchronized before claiming."""
    team.ROOT = root  # Spawn does not inherit pytest's monkeypatched module state.
    child = team.Board(path)
    ready.wait(timeout=10)
    try:
        child.claim(identifier, actor)
        output.put("claimed")
    except ValueError:
        output.put("refused")


def test_concurrent_processes_cannot_double_claim(board):
    board.add(task())
    context = multiprocessing.get_context("spawn")
    ready, output = context.Barrier(3), context.Queue()
    children = [
        context.Process(target=claim_worker, args=(board.path, team.ROOT, "TEST-001", "core", ready, output))
        for _ in range(2)
    ]
    for child in children:
        child.start()
    try:
        ready.wait(timeout=10)
        results = [output.get(timeout=10) for _ in children]
        for child in children:
            child.join(timeout=10)
            assert child.exitcode == 0
        assert sorted(results) == ["claimed", "refused"]
        with board.connect() as db:
            assert db.execute("SELECT COUNT(*) FROM history WHERE action='claimed'").fetchone()[0] == 1
    finally:
        for child in children:
            if child.is_alive():
                child.terminate()
                child.join(timeout=5)
        output.close()


def test_seed_does_not_reset_existing_ownership_or_status(board):
    assert board.add(task())
    board.claim("TEST-001", "core")
    before = board.rows()
    assert not board.add(task(title="Changed fixture seed"))
    assert board.rows() == before


def test_unknown_owner_and_unfinished_dependency_refuse_claim(board):
    board.add(task(dependencies=["TEST-999"]))
    with pytest.raises(ValueError, match="assigned to this role"):
        board.claim("TEST-001", "terra")
    with pytest.raises(ValueError, match="Dependencies"):
        board.claim("TEST-001", "core")
    assert board.rows()[0]["owner"] is None


def test_pause_survives_new_board_instance_and_resume_keeps_ownership(board):
    board.add(task())
    board.paused(True)
    recovered = team.Board(board.path)
    with pytest.raises(ValueError, match="paused"):
        recovered.claim("TEST-001", "core")
    recovered.paused(False)
    recovered.claim("TEST-001", "core")
    recovered.paused(True)
    recovered.paused(False)
    assert recovered.rows()[0]["owner"] == "core"
    assert recovered.rows()[0]["status"] == "Assigned"


def test_active_resource_budget_blocks_nonoverlapping_tasks(board):
    (team.ROOT / "configs/agent-office/policy.json").write_text('{"max_active_tasks":1}')
    board.add(task())
    board.add(task("TEST-002", "terra", ["different.py"]))
    board.claim("TEST-001", "core")
    with pytest.raises(ValueError, match="Active task limit"):
        board.claim("TEST-002", "terra")


@pytest.mark.parametrize("first,second", [
    ("src/example.py", "src/example.py"),
    ("src", "src/example.py"),
    ("src/example.py", "src"),
])
def test_same_and_parent_child_scopes_stay_owned_during_review(board, first, second):
    handoff(board, scope=[first])
    board.add(task("TEST-002", "terra", [second]))
    with pytest.raises(ValueError, match="Scope is owned"):
        board.claim("TEST-002", "terra")


def test_similar_but_distinct_paths_do_not_overlap(board):
    board.add(task(scope=["src"]))
    board.claim("TEST-001", "core")
    board.add(task("TEST-002", "terra", ["src-other"]))
    board.claim("TEST-002", "terra")
    assert len([row for row in board.rows() if row["status"] == "Assigned"]) == 2


@pytest.mark.parametrize("path", [
    ".env", ".aws/key", ".codex/config.toml", ".git/config", ".local/private.json",
    "apps/web/.env.local", "apps/api/.aws/credentials", "tools/.codex/auth.json",
    "apps/web/.local/private.json", "../outside.txt", "/tmp/outside-fixture.txt",
])
def test_private_or_external_paths_cannot_be_task_scope(board, path):
    with pytest.raises(ValueError):
        board.add(task(scope=[path]))
    assert board.rows() == []


def test_symlink_outside_repository_refused(board, tmp_path):
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.mkdir()
    (team.ROOT / "escape").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError):
        board.add(task(scope=["escape/secret.txt"]))


def test_owner_and_claim_required_before_active_progress(board):
    board.add(task())
    with pytest.raises(ValueError, match="Claim"):
        board.update("TEST-001", "atlas", "In progress", "SYNTHETIC no claim")
    board.claim("TEST-001", "core")
    with pytest.raises(ValueError, match="owner"):
        board.update("TEST-001", "terra", "Under review", "SYNTHETIC other role")


def test_unclaimed_work_cannot_be_handed_off_for_review(board):
    board.add(task())
    with pytest.raises(ValueError):
        board.update("TEST-001", "atlas", "Under review", "SYNTHETIC no implementation claim")


def test_completion_requires_independent_review_after_latest_handoff(board):
    handoff(board)
    with pytest.raises(ValueError, match="Independent review"):
        board.update("TEST-001", "atlas", "Completed", "SYNTHETIC no review")
    with pytest.raises(ValueError, match="independent reviewer|self-review"):
        board.review("TEST-001", "core", evidence())
    board.review("TEST-001", "sentinel", evidence())
    board.update("TEST-001", "core", "Under review", "SYNTHETIC newer handoff")
    with pytest.raises(ValueError, match="Independent review"):
        board.update("TEST-001", "atlas", "Completed", "SYNTHETIC stale review")
    board.review("TEST-001", "sentinel", evidence())
    board.update("TEST-001", "atlas", "Completed", "SYNTHETIC independent integration")
    assert board.rows()[0]["status"] == "Completed"


def test_even_an_allowed_reviewer_cannot_approve_own_implementation(board):
    handoff(board, agent="sentinel")
    with pytest.raises(ValueError, match="self-review"):
        board.review("TEST-001", "sentinel", evidence())


@pytest.mark.parametrize("change", ["alter", "delete"])
def test_changed_or_missing_review_evidence_invalidates_approval(board, change):
    handoff(board)
    path = team.ROOT / evidence()
    board.review("TEST-001", "sentinel", str(path.relative_to(team.ROOT)))
    path.write_text("SYNTHETIC changed evidence") if change == "alter" else path.unlink()
    with pytest.raises(ValueError):
        board.update("TEST-001", "atlas", "Completed", "SYNTHETIC stale evidence")
    assert board.rows()[0]["status"] == "Under review"


def test_post_review_owned_source_change_invalidates_approval(board):
    path = team.ROOT / "src/example.py"
    path.parent.mkdir()
    path.write_text("# SYNTHETIC reviewed version\n")
    handoff(board)
    board.review("TEST-001", "sentinel", evidence())
    path.write_text("# SYNTHETIC changed after review\n")
    with pytest.raises(ValueError):
        board.update("TEST-001", "atlas", "Completed", "SYNTHETIC unreviewed source")


@pytest.mark.parametrize("change", ["add", "delete", "linked-directory"])
def test_post_review_directory_membership_change_invalidates_approval(board, change):
    directory = team.ROOT / "src"
    directory.mkdir()
    source = directory / "example.py"
    source.write_text("# SYNTHETIC reviewed source\n")
    handoff(board, scope=["src"])
    board.review("TEST-001", "sentinel", evidence())
    if change == "add":
        (directory / "extra.py").write_text("# SYNTHETIC unreviewed source\n")
    elif change == "delete":
        source.unlink()
    else:
        target = team.ROOT / "shared"
        target.mkdir()
        (target / "extra.py").write_text("# SYNTHETIC unreviewed linked source\n")
        (directory / "linked").symlink_to(target, target_is_directory=True)
    with pytest.raises(ValueError):
        board.update("TEST-001", "atlas", "Completed", "SYNTHETIC unreviewed membership change")


def test_scientific_task_needs_additional_seismo_review(board):
    handoff(board, scientific_review_required=True)
    board.review("TEST-001", "sentinel", evidence())
    with pytest.raises(ValueError, match="Seismo"):
        board.update("TEST-001", "atlas", "Completed", "SYNTHETIC scientific integration")
    board.review("TEST-001", "seismo", evidence())
    board.update("TEST-001", "atlas", "Completed", "SYNTHETIC two independent reviews")


def test_rejected_review_blocks_completion_and_preserves_history(board):
    handoff(board)
    board.review("TEST-001", "sentinel", evidence(), approved=False)
    assert board.rows()[0]["status"] == "Blocked"
    with pytest.raises(ValueError):
        board.update("TEST-001", "atlas", "Completed", "SYNTHETIC rejection ignored")
    with board.connect() as db:
        with pytest.raises(sqlite3.IntegrityError, match="Append-only"):
            db.execute("DELETE FROM history")
        with pytest.raises(sqlite3.IntegrityError, match="Append-only"):
            db.execute("UPDATE history SET actor='atlas'")


def test_completed_work_cannot_be_silently_reopened(board):
    handoff(board)
    board.review("TEST-001", "sentinel", evidence())
    board.update("TEST-001", "atlas", "Completed", "SYNTHETIC verified integration")
    with pytest.raises(ValueError):
        board.update("TEST-001", "atlas", "Blocked", "SYNTHETIC unreviewed reset")
    assert board.rows()[0]["status"] == "Completed"


def test_completed_status_cannot_bypass_review_at_task_creation(board):
    with pytest.raises(ValueError):
        board.add(task(status="Completed"))


@pytest.mark.parametrize("mismatch", ["created", "uid", "group", "command"])
def test_stop_never_signals_unowned_or_recycled_process(board, monkeypatch, mismatch):
    import psutil

    board.add(task())
    board.claim("TEST-001", "core")
    board.bind("TEST-001", 8765, 100.0)
    process = SimpleNamespace(
        pid=8765,
        create_time=lambda: 101.0 if mismatch == "created" else 100.0,
        uids=lambda: SimpleNamespace(real=os.getuid() + 1 if mismatch == "uid" else os.getuid()),
        cmdline=lambda: ["/bin/python", "unrelated.py"] if mismatch == "command" else ["/bin/codex"],
    )
    monkeypatch.setattr(psutil, "Process", lambda pid: process)
    monkeypatch.setattr(team.os, "getpgid", lambda pid: 9999 if mismatch == "group" else 8765)
    monkeypatch.setattr(team.os, "killpg", lambda *args: pytest.fail("Unowned group was signalled"))
    with pytest.raises(ValueError, match="identity mismatch"):
        board.stop("TEST-001")


def test_matching_owned_process_receives_only_interrupt(board, monkeypatch):
    import psutil

    board.add(task())
    board.claim("TEST-001", "core")
    board.bind("TEST-001", 8765, 100.0)
    process = SimpleNamespace(pid=8765, create_time=lambda: 100.0,
                              uids=lambda: SimpleNamespace(real=os.getuid()), cmdline=lambda: ["/bin/codex"])
    monkeypatch.setattr(psutil, "Process", lambda pid: process)
    monkeypatch.setattr(team.os, "getpgid", lambda pid: 8765)
    signals = []
    monkeypatch.setattr(team.os, "killpg", lambda *args: signals.append(args))
    board.stop("TEST-001")
    assert signals == [(8765, signal.SIGINT)]
    assert board.rows()[0]["pid"] == 8765  # Not declared exited merely because SIGINT was sent.


def test_recovered_live_process_blocks_a_new_assignment(board):
    handoff(board)
    board.bind("TEST-001", 8765, 100.0)
    (team.ROOT / "configs/agent-office/policy.json").write_text('{"max_active_tasks":1}')
    board.add(task("TEST-002", "terra", ["other.py"]))
    with pytest.raises(ValueError, match="Active task limit"):
        team.Board(board.path).claim("TEST-002", "terra")


@pytest.mark.parametrize("status", ["Assigned", "In progress", "Testing", "Under review", "Blocked"])
def test_recovery_releases_only_proven_dead_group_and_preserves_review(board, monkeypatch, status):
    import psutil

    board.add(task())
    board.claim("TEST-001", "core")
    board.update("TEST-001", "core", status, "SYNTHETIC pre-interruption state")
    board.bind("TEST-001", 8765, 100.0)
    probes = []

    def missing_process(pid):
        raise psutil.NoSuchProcess(pid)

    def missing_group(pid, sig):
        probes.append((pid, sig))
        assert sig == 0  # Existence probe only; no interrupt/termination signal.
        raise ProcessLookupError

    monkeypatch.setattr(psutil, "Process", missing_process)
    monkeypatch.setattr(team.os, "killpg", missing_group)
    monkeypatch.setattr(team.subprocess, "Popen", lambda *a, **kw: pytest.fail("Recovery restarted work"))
    assert board.recover() == ["TEST-001"]
    row = board.rows()[0]
    assert row["pid"] is None and row["owner"] == "core"
    assert row["status"] == ("Blocked" if status in team.ACTIVE else status)
    assert probes == [(8765, 0)]
    with board.connect() as db:
        journal = db.execute("SELECT * FROM history WHERE action='interrupted_process_reconciled'").fetchall()
        assert len(journal) == 1 and "no longer exist" in json.loads(journal[0]["details"])["reason"]
    assert board.recover() == []  # Repeated manual recovery does not manufacture more interruptions.


def test_reused_pid_is_released_without_signalling_unrelated_process(board, monkeypatch):
    import psutil

    board.add(task())
    board.claim("TEST-001", "core")
    board.bind("TEST-001", 8765, 100.0)
    monkeypatch.setattr(psutil, "Process", lambda pid: SimpleNamespace(create_time=lambda: 200.0))
    monkeypatch.setattr(team.os, "killpg", lambda *a: pytest.fail("Reused PID group was contacted"))
    assert board.recover() == ["TEST-001"]
    row = board.rows()[0]
    assert row["pid"] is None and row["status"] == "Blocked"


@pytest.mark.parametrize("situation", ["matching-live", "surviving-group", "process-denied", "group-denied"])
def test_ambiguous_or_live_ownership_is_never_cleared(board, monkeypatch, situation):
    import psutil

    board.add(task())
    board.claim("TEST-001", "core")
    board.bind("TEST-001", 8765, 100.0)
    before = board.rows()
    probes = []

    def process(pid):
        if situation == "matching-live":
            return SimpleNamespace(create_time=lambda: 100.0)
        if situation == "process-denied":
            raise psutil.AccessDenied(pid)
        raise psutil.NoSuchProcess(pid)

    def group(pid, sig):
        probes.append((pid, sig))
        assert sig == 0
        if situation == "group-denied":
            raise PermissionError

    monkeypatch.setattr(psutil, "Process", process)
    monkeypatch.setattr(team.os, "killpg", group)
    assert board.recover() == [] and board.rows() == before
    assert probes == ([(8765, 0)] if situation in {"surviving-group", "group-denied"} else [])
    with board.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM history WHERE action='interrupted_process_reconciled'").fetchone()[0] == 0


def test_record_without_original_process_identity_requires_manual_inspection(board, monkeypatch):
    board.add(task())
    board.claim("TEST-001", "core")
    with board.connect() as db:
        db.execute("UPDATE tasks SET pid=8765 WHERE id='TEST-001'")
    before = board.rows()
    monkeypatch.setattr(team.os, "killpg", lambda *a: pytest.fail("Unknown process was contacted"))
    assert board.recover() == [] and board.rows() == before


def test_explicit_resume_reconciles_but_never_reclaims_or_restarts(board, monkeypatch):
    import psutil

    board.add(task())
    board.claim("TEST-001", "core")
    board.bind("TEST-001", 8765, 100.0)
    board.paused(True)

    def missing_process(pid):
        raise psutil.NoSuchProcess(pid)

    def missing_group(pid, sig):
        assert sig == 0
        raise ProcessLookupError

    monkeypatch.setattr(psutil, "Process", missing_process)
    monkeypatch.setattr(team.os, "killpg", missing_group)
    monkeypatch.setattr(team, "Board", lambda: board)
    monkeypatch.setattr("sys.argv", ["team", "resume"])
    monkeypatch.setattr(team.subprocess, "Popen", lambda *a, **kw: pytest.fail("Resume launched work"))
    team.main()
    row = board.rows()[0]
    assert row["status"] == "Blocked" and row["pid"] is None and row["owner"] == "core"
    assert not board.paused()


def test_verified_host_reboot_recovers_without_reinterpreting_any_pid(board, monkeypatch):
    import psutil

    handoff(board)
    board.bind("TEST-001", 8765, 100.0)
    original = team.process_context()
    monkeypatch.setattr(team, "process_context", lambda: original | {
        "boot_id": "00000000-0000-4000-8000-000000000001",
    })
    monkeypatch.setattr(psutil, "Process", lambda *a: pytest.fail("Reboot recovery inspected a new boot's PID"))
    monkeypatch.setattr(team.os, "killpg", lambda *a: pytest.fail("Reboot recovery contacted a process group"))
    assert board.recover() == ["TEST-001"]
    assert board.rows()[0]["status"] == "Under review" and board.rows()[0]["pid"] is None


def test_same_boot_different_pid_namespace_keeps_ownership_untouched(board, monkeypatch):
    import psutil

    handoff(board)
    board.bind("TEST-001", 8765, 100.0)
    before, context = board.rows(), team.process_context()
    monkeypatch.setattr(team, "process_context", lambda: context | {"pid_namespace": "pid:[999999]"})
    monkeypatch.setattr(psutil, "Process", lambda *a: pytest.fail("A foreign namespace PID was inspected"))
    monkeypatch.setattr(team.os, "killpg", lambda *a: pytest.fail("A foreign namespace group was contacted"))
    assert board.recover() == [] and board.rows() == before


@pytest.mark.parametrize("saved_context", [
    None,
    {},
    {"pid_namespace": "pid:[999999]"},
    {"boot_id": None, "pid_namespace": "pid:[999999]"},
    {"boot_id": "", "pid_namespace": "pid:[999999]"},
    "UNKNOWN SYNTHETIC CONTEXT",
])
def test_unknown_or_malformed_process_context_never_releases_ownership(board, monkeypatch, saved_context):
    import psutil

    handoff(board)
    board.bind("TEST-001", 8765, 100.0)
    with board.connect() as db:
        board.record(db, "TEST-001", "atlas", "process_started", {
            "pid": 8765, "created": 100.0, "context": saved_context,
        })
    before = board.rows()
    monkeypatch.setattr(psutil, "Process", lambda *a: pytest.fail("Unknown ownership inspected a process"))
    monkeypatch.setattr(team.os, "killpg", lambda *a: pytest.fail("Unknown ownership contacted a group"))
    assert board.recover() == [] and board.rows() == before


@pytest.mark.parametrize("change", ["boot", "namespace"])
def test_stop_refuses_changed_process_context_before_pid_lookup(board, monkeypatch, change):
    import psutil

    board.add(task())
    board.claim("TEST-001", "core")
    board.bind("TEST-001", 8765, 100.0)
    context = team.process_context()
    context = context | ({"boot_id": "00000000-0000-4000-8000-000000000001"} if change == "boot"
                         else {"pid_namespace": "pid:[999999]"})
    monkeypatch.setattr(team, "process_context", lambda: context)
    monkeypatch.setattr(psutil, "Process", lambda *a: pytest.fail("Stop inspected mismatched context's PID"))
    monkeypatch.setattr(team.os, "killpg", lambda *a: pytest.fail("Stop signalled mismatched context"))
    with pytest.raises(ValueError, match="boot or PID namespace"):
        board.stop("TEST-001")


def test_office_owned_rejects_reused_pid_without_any_signal(tmp_path, monkeypatch):
    path = tmp_path / "native-process.json"
    path.write_text('{"pid":8765,"created":100.0}')
    monkeypatch.setattr(office, "PID", path)
    monkeypatch.setattr(office.psutil, "Process", lambda pid: SimpleNamespace(create_time=lambda: 101.0))
    assert office.owned() is None


def test_protected_codex_setup_stops_after_dry_run(tmp_path, monkeypatch):
    monkeypatch.setattr(configure_office, "ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["configure_office", "--apply"])
    monkeypatch.setattr(configure_office.shutil, "which", lambda value: "/bin/node")
    monkeypatch.setattr(configure_office.os, "access", lambda *args: False)
    calls = []
    monkeypatch.setattr(configure_office.subprocess, "run", lambda args, **kw:
                        (calls.append(args) or SimpleNamespace(returncode=0)))
    with pytest.raises(SystemExit) as error:
        configure_office.main()
    assert error.value.code == 1
    assert len(calls) == 1 and "--dry-run" in calls[0]
    assert not (tmp_path / ".local/agent-office/backups").exists()
