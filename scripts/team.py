"""Small local task ledger. SQLite claims, scoped ownership, independent reviews; no agent loops."""

import argparse
import hashlib
import json
import os
import re
import signal
import sqlite3
import subprocess
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROLES = {"atlas", "pixel", "core", "terra", "nexus", "neural", "seismo", "sentinel", "forge"}
STATES = {
    "Backlog", "Ready", "Assigned", "In progress", "Blocked", "Under review", "Testing",
    "Completed", "Failed", "Requires user approval",
}
ACTIVE = {"Assigned", "In progress", "Testing"}


def now():
    return datetime.now(UTC).isoformat()


def local_path(value):
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT) or path == ROOT:
        raise ValueError("Use a specific path inside this repository")
    for part in path.relative_to(ROOT).parts:
        if part in {".git", ".codex", ".agents", ".aws", ".local"} or (
            part.startswith(".env") and part != ".env.example"
        ):
            raise ValueError("Protected configuration, credentials and private state are not task scope")
    return path


def overlaps(a, b):
    return a == b or a.is_relative_to(b) or b.is_relative_to(a)


def process_context():
    return {"pid_namespace": os.readlink("/proc/self/ns/pid"),
            "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip()}


def valid_process_context(value):
    return (isinstance(value, dict) and isinstance(value.get("boot_id"), str)
            and isinstance(value.get("pid_namespace"), str)
            and bool(re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", value["boot_id"]))
            and bool(re.fullmatch(r"pid:\[\d+\]", value["pid_namespace"])))


def scope_identity(scope):
    """Bounded source digest; require narrower scopes instead of reading large/secret trees."""
    result = {}
    for name in scope:
        path = local_path(name)
        paths = path.rglob("*") if path.is_dir() else [path]
        for item in paths:
            if item.is_symlink():
                raise ValueError("Review scope contains a linked path; narrow it before review")
            if "__pycache__" in item.parts or not item.is_file():
                continue
            local_path(str(item.relative_to(ROOT)))
            if item.stat().st_size > 2 * 1024**2 or len(result) >= 1000:
                raise ValueError("Review scope is too broad, large or linked; narrow it before review")
            result[str(item.relative_to(ROOT))] = hashlib.sha256(item.read_bytes()).hexdigest()
        if not path.exists():
            result[name] = None
    return result


class Board:
    def __init__(self, path=None):
        self.path = Path(path or ROOT / ".local/agent-office/team.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                  status TEXT NOT NULL, owner TEXT, updated TEXT NOT NULL, pid INTEGER);
                CREATE TABLE IF NOT EXISTS history(seq INTEGER PRIMARY KEY AUTOINCREMENT,
                  task TEXT NOT NULL, at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
                  details TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TRIGGER IF NOT EXISTS history_no_update BEFORE UPDATE ON history
                  BEGIN SELECT RAISE(ABORT,'Append-only task history'); END;
                CREATE TRIGGER IF NOT EXISTS history_no_delete BEFORE DELETE ON history
                  BEGIN SELECT RAISE(ABORT,'Append-only task history'); END;
            """)
        self.path.chmod(0o600)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("PRAGMA synchronous=FULL")
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def record(self, db, task, actor, action, details):
        db.execute("INSERT INTO history(task,at,actor,action,details) VALUES(?,?,?,?,?)",
                   (task, now(), actor, action, json.dumps(details, sort_keys=True)))

    def add(self, task):
        required = {"id", "title", "description", "agent", "priority", "status", "dependencies", "scope",
                    "acceptance", "documentation", "tests", "limitations"}
        if not required <= task.keys() or task["agent"] not in ROLES or task["status"] not in STATES:
            raise ValueError("Invalid task schema, role or status")
        if task["status"] not in {"Backlog", "Ready"}:
            raise ValueError("New tasks must start in Backlog or Ready; completed work requires claim and review")
        if not re.fullmatch(r"[A-Z]+-\d{3,6}", task["id"]):
            raise ValueError("Task ID must look like OFFICE-001")
        for scope in task["scope"]:
            local_path(scope)
        with self.connect() as db:
            existing = db.execute("SELECT 1 FROM tasks WHERE id=?", (task["id"],)).fetchone()
            if existing:
                return False  # Idempotent seed never resets progress.
            db.execute("INSERT INTO tasks VALUES(?,?,?,?,?,NULL)",
                       (task["id"], json.dumps(task), task["status"], None, now()))
            self.record(db, task["id"], "atlas", "created", task)
        return True

    def rows(self):
        with self.connect() as db:
            return [dict(r) | {"task": json.loads(r["payload"])}
                    for r in db.execute("SELECT * FROM tasks ORDER BY id")]

    def paused(self, value=None):
        with self.connect() as db:
            if value is not None:
                db.execute("INSERT OR REPLACE INTO settings VALUES('paused',?)", (str(int(value)),))
                self.record(db, "*", "atlas", "paused" if value else "resumed", {})
            row = db.execute("SELECT value FROM settings WHERE key='paused'").fetchone()
            return bool(row and row[0] == "1")

    def claim(self, identifier, actor):
        if actor not in ROLES:
            raise ValueError("Unknown agent")
        with self.connect() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (identifier,)).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            if row["status"] == "Completed":
                raise ValueError("Completed tasks stay recorded; create a follow-up task instead")
            task = json.loads(row["payload"])
            paused = db.execute("SELECT value FROM settings WHERE key='paused'").fetchone()
            if paused and paused[0] == "1":
                raise ValueError("New assignments are paused")
            if row["status"] != "Ready" or task["agent"] != actor:
                raise ValueError("Task must be Ready and assigned to this role")
            others = db.execute("SELECT * FROM tasks").fetchall()
            policy = json.loads((ROOT / "configs/agent-office/policy.json").read_text())
            if sum(r["status"] in ACTIVE or r["pid"] is not None for r in others) >= policy["max_active_tasks"]:
                raise ValueError("Active task limit reached; finish or hand off the existing task")
            done = {r["id"] for r in others if r["status"] == "Completed"}
            if not set(task["dependencies"]) <= done:
                raise ValueError("Dependencies have not been verified complete")
            for other in others:
                if other["status"] in ACTIVE | {"Under review"} and other["id"] != identifier:
                    for a in task["scope"]:
                        for b in json.loads(other["payload"])["scope"]:
                            if overlaps(local_path(a), local_path(b)):
                                raise ValueError(f"Scope is owned by {other['id']}: {a}")
            db.execute("UPDATE tasks SET status='Assigned',owner=?,updated=? WHERE id=?",
                       (actor, now(), identifier))
            self.record(db, identifier, actor, "claimed", {"scope": task["scope"]})
            return task

    def update(self, identifier, actor, status, evidence):
        if status not in STATES or actor not in ROLES or not evidence.strip():
            raise ValueError("A valid status, role and concrete evidence are required")
        with self.connect() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (identifier,)).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            if row["status"] == "Completed":
                raise ValueError("Completed tasks stay recorded; create a follow-up task instead")
            if status == "Under review" and (not row["owner"] or row["status"] not in ACTIVE | {"Under review"}):
                raise ValueError("Only claimed implementation work can be handed off for review")
            if status == "Completed":
                if actor != "atlas" or row["status"] != "Under review":
                    raise ValueError("Atlas integrates independently reviewed work only")
                handoff = db.execute("SELECT MAX(seq) FROM history WHERE task=? AND action='Under review'",
                                     (identifier,)).fetchone()[0] or 0
                reviews = db.execute("SELECT actor,action,details FROM history WHERE task=? AND seq>? "
                                     "AND action IN ('approved','rejected') ORDER BY seq DESC",
                                     (identifier, handoff)).fetchall()
                if not reviews or reviews[0]["action"] != "approved":
                    raise ValueError("Independent review with test evidence is required")
                checked_reviewers = set()
                for review in reviews:
                    if review["actor"] in checked_reviewers:
                        continue
                    checked_reviewers.add(review["actor"])
                    if review["action"] != "approved":
                        continue
                    details = json.loads(review["details"])
                    path = local_path(details["evidence"])
                    if (not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != details["sha256"]
                            or scope_identity(json.loads(row["payload"])["scope"]) != details.get("scope_sha256")):
                        raise ValueError("Review evidence or source scope changed; independent review must be repeated")
                if json.loads(row["payload"]).get("scientific_review_required") and not any(
                    r["actor"] == "seismo" and r["action"] == "approved" for r in reviews
                ):
                    raise ValueError("Scientific changes also require Seismo review")
            elif actor not in {row["owner"], "atlas"}:
                raise ValueError("Only the owner or Atlas may update progress")
            if status in {"Assigned", "In progress", "Testing"} and row["status"] not in ACTIVE:
                raise ValueError("Claim the task through the resource/ownership gate first")
            if status == "Ready" and row["status"] not in {"Blocked", "Failed", "Backlog", "Requires user approval"}:
                raise ValueError("Only interrupted or backlog tasks can return to Ready")
            db.execute("UPDATE tasks SET status=?,updated=? WHERE id=?", (status, now(), identifier))
            self.record(db, identifier, actor, status, {"evidence": evidence})

    def bind(self, identifier, pid, created):
        with self.connect() as db:
            db.execute("UPDATE tasks SET pid=? WHERE id=?", (pid, identifier))
            self.record(db, identifier, "atlas", "process_started",
                        {"pid": pid, "created": created, "context": process_context()})

    def unbind(self, identifier):
        with self.connect() as db:
            db.execute("UPDATE tasks SET pid=NULL WHERE id=?", (identifier,))
            self.record(db, identifier, "atlas", "process_exited", {})

    def stop(self, identifier):
        import psutil

        with self.connect() as db:
            row = db.execute("SELECT pid FROM tasks WHERE id=?", (identifier,)).fetchone()
            event = db.execute("SELECT details FROM history WHERE task=? AND action='process_started' "
                               "ORDER BY seq DESC LIMIT 1", (identifier,)).fetchone()
            if not row or not row[0] or not event:
                raise ValueError("No owned CLI process; use the original native session's Interrupt control")
            saved = json.loads(event[0])
            if saved.get("context") != process_context():
                raise ValueError("Different boot or PID namespace; refusing to signal an unknown process")
            try:
                process = psutil.Process(row[0])
                if (process.pid != saved["pid"] or process.create_time() != saved["created"]
                        or process.uids().real != os.getuid() or os.getpgid(process.pid) != process.pid
                        or not any("codex" in Path(arg).name for arg in process.cmdline()[:2])):
                    raise ValueError("Process identity mismatch; refusing to signal it")
                os.killpg(process.pid, signal.SIGINT)
                self.record(db, identifier, "atlas", "stop_requested", {"pid": process.pid})
            except psutil.NoSuchProcess as error:
                raise ValueError("Process already exited; inspect its saved log and update the task") from error

    def recover(self):
        """Reconcile recorded CLI PIDs, never restart jobs or signal a possibly unrelated process."""
        import psutil

        recovered = []
        with self.connect() as db:
            for row in db.execute("SELECT * FROM tasks WHERE pid IS NOT NULL").fetchall():
                event = db.execute("SELECT details FROM history WHERE task=? AND action='process_started' "
                                   "ORDER BY seq DESC LIMIT 1", (row["id"],)).fetchone()
                if not event:
                    continue  # Unknown ownership must be manually inspected, never guessed.
                saved = json.loads(event[0])
                context = process_context()
                if saved.get("pid") != row["pid"] or not valid_process_context(saved.get("context")):
                    continue
                if saved["context"]["boot_id"] != context["boot_id"]:
                    reason = "Host rebooted; the original process cannot still be running"
                elif saved["context"]["pid_namespace"] != context["pid_namespace"]:
                    continue  # Same-host different namespace must not reinterpret another namespace's PIDs.
                else:
                    reason = None
                try:
                    if reason is None:
                        process = psutil.Process(row["pid"])
                        if process.create_time() == saved["created"]:
                            continue  # Still running; leave every status and ownership field intact.
                        reason = "Recorded PID was reused; original process no longer exists"
                except psutil.NoSuchProcess:
                    try:
                        os.killpg(row["pid"], 0)  # Existence check only, no signal delivered.
                    except ProcessLookupError:
                        reason = "Recorded process and process group no longer exist"
                    except PermissionError:
                        continue
                    else:
                        continue  # Children may still run in the recorded group; retain ownership.
                except psutil.AccessDenied:
                    continue
                status = "Blocked" if row["status"] in ACTIVE else row["status"]
                db.execute("UPDATE tasks SET pid=NULL,status=?,updated=? WHERE id=?", (status, now(), row["id"]))
                self.record(db, row["id"], "atlas", "interrupted_process_reconciled", {"reason": reason})
                recovered.append(row["id"])
        return recovered

    def review(self, identifier, actor, evidence_path, approved=True):
        path = local_path(evidence_path)
        if actor not in {"sentinel", "seismo", "forge", "atlas"} or not path.is_file():
            raise ValueError("Review requires an independent reviewer and an existing evidence file")
        with self.connect() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (identifier,)).fetchone()
            if row is None or row["status"] != "Under review" or actor == row["owner"]:
                raise ValueError("Cannot self-review; implementation must be Under review")
            self.record(db, identifier, actor, "approved" if approved else "rejected",
                        {"evidence": evidence_path, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                         "scope_sha256": scope_identity(json.loads(row["payload"])["scope"])})
            if not approved:
                db.execute("UPDATE tasks SET status='Blocked',updated=? WHERE id=?", (now(), identifier))


def resources():
    import psutil

    from seismoai.resources import snapshot

    policy = json.loads((ROOT / "configs/agent-office/policy.json").read_text())
    state = snapshot()
    state["cpu_percent"] = psutil.cpu_percent(interval=0.1)
    state["load_average"] = list(os.getloadavg())
    if state["available_mb"] < policy["min_available_mb"] or state["disk_free_gb"] < policy["min_disk_free_gb"]:
        raise ValueError(f"Resource gate prevents launching: {state}")
    return state


def prompt(task):
    role = ROOT / f"docs/agent-office/roles/{task['agent']}.md"
    return (role.read_text() + "\nRead AGENTS.md and PROGRESS.md. Perform this task only:\n"
            + json.dumps(task, indent=2) + "\nRespect file ownership. Do not spawn other agents, train models, "
            "change permissions, or promote forecasts. Save evidence and hand off for independent review. "
            "Use Agent Office status/peers when available; genuine activity only.")


def run_task(board, identifier):
    state = resources()
    task = next((r["task"] for r in board.rows() if r["id"] == identifier), None)
    if not task:
        raise ValueError("Unknown task")
    auth = subprocess.run(["codex", "login", "status"], capture_output=True, text=True, timeout=10)
    if auth.returncode or "Logged in using ChatGPT" not in auth.stdout + auth.stderr:
        raise ValueError("Existing ChatGPT Codex login is required; no API-key billing is configured here")
    if os.environ.get("OPENAI_API_KEY"):
        raise ValueError("OPENAI_API_KEY is present; use a terminal without it for this subscription-only workflow")
    board.claim(identifier, task["agent"])
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    folder = ROOT / ".local/agent-office/runs" / f"{identifier}-{stamp}"
    folder.mkdir(parents=True, mode=0o700)
    (folder / "prompt.txt").write_text(prompt(task))
    office_cli = ROOT / "tools/agent-office/node_modules/theagentoffice/dist/cli.js"
    args = ["codex", "-c", 'agents.enabled=false', "-c", "mcp_servers.agentoffice.command=\"node\"",
            "-c", "mcp_servers.agentoffice.args=" + json.dumps([str(office_cli), "mcp", "--agent", "codex"]),
            "exec", "--skip-git-repo-check", "--json", "-"]
    # Inherit existing authentication, provider, approval and sandbox settings. No billing keys or bypass flags.
    env = os.environ | {"AGENT_OFFICE_HOME": str(ROOT / ".local/agent-office"),
                        "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2"}
    print(json.dumps({"task": identifier, "resources": state, "private_log": str(folder.relative_to(ROOT))}))
    board.update(identifier, task["agent"], "In progress", "Starting one Codex CLI task; private run log created")
    process = None
    try:
        with (folder / "events.jsonl").open("w") as out, (folder / "stderr.log").open("w") as err:
            import psutil

            process = subprocess.Popen(args, cwd=ROOT, env=env, text=True, stdin=subprocess.PIPE,
                                       stdout=out, stderr=err, start_new_session=True)
            board.bind(identifier, process.pid, psutil.Process(process.pid).create_time())
            process.stdin.write(prompt(task))
            process.stdin.close()
            started = time.monotonic()
            while process.poll() is None:
                time.sleep(2)
                try:
                    resources()
                    if time.monotonic() - started > 2700:
                        raise ValueError("45-minute task budget reached")
                except (ValueError, KeyboardInterrupt):
                    board.stop(identifier)
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        pass
                    raise
        board.update(identifier, task["agent"], "Under review" if process.returncode == 0 else "Failed",
                     f"Codex CLI exit {process.returncode}; private log {folder.relative_to(ROOT)}. Not completion proof.")
    except (OSError, ValueError, KeyboardInterrupt) as error:
        if process is not None and process.poll() is None:
            board.stop(identifier)
        board.update(identifier, task["agent"], "Blocked", f"Interrupted launcher: {type(error).__name__}; inspect private log")
        raise ValueError("Task interrupted; inspect private logs before returning it to Ready") from error
    finally:
        if process is not None and process.poll() is not None:
            board.unbind(identifier)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "status", "next", "claim", "update", "review", "pause",
                                           "resume", "run", "stop", "create", "history", "reviews", "resources", "prompt"])
    parser.add_argument("id", nargs="?")
    parser.add_argument("--by", choices=sorted(ROLES), default="atlas")
    parser.add_argument("--status", choices=sorted(STATES))
    parser.add_argument("--evidence", default="")
    parser.add_argument("--file")
    parser.add_argument("--reject", action="store_true")
    args = parser.parse_args()
    board = Board()
    try:
        if args.command == "init":
            for task in json.loads((ROOT / "configs/agent-office/tasks.json").read_text()):
                board.add(task)
        elif args.command == "create":
            board.add(json.loads(local_path(args.file).read_text()))
        elif args.command == "claim":
            print(json.dumps(board.claim(args.id, args.by), indent=2))
        elif args.command == "update":
            board.update(args.id, args.by, args.status, args.evidence)
        elif args.command == "review":
            board.review(args.id, args.by, args.evidence, not args.reject)
        elif args.command == "pause":
            board.paused(True)
        elif args.command == "resume":
            print("Reconciled interrupted CLI tasks:", board.recover())
            board.paused(False)
            print("Assignments unpaused. Inspect active tasks/history; no workers restarted.")
        elif args.command == "run":
            run_task(board, args.id)
        elif args.command == "stop":
            board.stop(args.id)
        elif args.command == "prompt":
            print(prompt(next(r["task"] for r in board.rows() if r["id"] == args.id)))
        elif args.command == "resources":
            print(json.dumps(resources(), indent=2))
        elif args.command == "history":
            with board.connect() as db:
                print(json.dumps([dict(r) for r in db.execute("SELECT * FROM history WHERE task=? ORDER BY seq",
                                                           (args.id,))], indent=2))
        else:
            rows = board.rows()
            done = {r["id"] for r in rows if r["status"] == "Completed"}
            if args.command == "reviews":
                rows = [r for r in rows if r["status"] == "Under review"]
            if args.command == "next":
                if board.paused():
                    print("Assignments paused; no new worker will launch.")
                    return
                if any(r["status"] in ACTIVE or r["pid"] is not None for r in rows):
                    print("A task is active or still owns a process; no additional assignment.")
                    return
                rows = sorted([r for r in rows if r["status"] == "Ready"
                               and set(r["task"]["dependencies"]) <= done],
                              key=lambda r: (r["task"]["priority"], r["id"]))[:1]
                print("Next ready task (claim/resource/scope checks still apply; no worker launched):")
            for r in rows:
                print(f"{r['id']:14} {r['status']:23} {r['owner'] or r['task']['agent']:9} {r['task']['title']}")
    except (ValueError, StopIteration) as error:
        parser.exit(1, f"team: {error}\n")


if __name__ == "__main__":
    main()
