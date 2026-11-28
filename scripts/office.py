"""Manage only this project's native Agent Office process; never stop unrelated agents/services."""

import argparse
import json
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".local/agent-office"
CLI = ROOT / "tools/agent-office/node_modules/theagentoffice/dist/cli.js"
PID = STATE / "native-process.json"


def owned():
    try:
        record = json.loads(PID.read_text())
        process = psutil.Process(record["pid"])
        if (process.create_time() == record["created"] and str(CLI) in process.cmdline()
                and process.uids().real == os.getuid()):
            return process
    except (OSError, ValueError, KeyError, psutil.Error):
        pass
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["start", "status", "stop", "open", "doctor", "dry-run"])
    args = parser.parse_args()
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    process = owned()
    if args.command == "status":
        print(json.dumps({"native_running": bool(process), "pid": process.pid if process else None,
                          "url": "http://127.0.0.1:4747", "observer_check": "make office-observer-status"}))
        return
    if args.command == "stop":
        if process:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=10)
            except psutil.TimeoutExpired:
                parser.exit(1, "Office has not stopped; inspect its own terminal. No unrelated process was signalled.\n")
            PID.unlink(missing_ok=True)
        print("Native office stopped" if process else "No owned native office process")
        return
    if not CLI.exists():
        parser.exit(1, "Run make office-setup first (pinned package; no global install).\n")
    env = os.environ | {"AGENT_OFFICE_HOME": str(STATE)}
    node = shutil.which("node")
    if args.command in {"open", "doctor", "dry-run"}:
        tail = ["install", "--dry-run", "--agents", "codex"] if args.command == "dry-run" else [args.command]
        raise SystemExit(subprocess.run([node, str(CLI), *tail], cwd=ROOT, env=env).returncode)
    if process:
        print("Office already running: http://127.0.0.1:4747")
        return
    memory = psutil.virtual_memory().available / 1048576
    if memory < 700:
        parser.exit(1, f"Resource gate: only {memory:.0f} MiB available; no office started.\n")
    from seismoai.durable import write_json

    with (STATE / "office.log").open("a") as log:
        child = subprocess.Popen([node, str(CLI), "--local-only", "--agents", "codex", "--host", "127.0.0.1",
                                  "--port", "4747", "--no-open"], cwd=ROOT, env=env,
                                 stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    time.sleep(1)
    if child.poll() is not None:
        parser.exit(1, "Native office could not start; inspect .local/agent-office/office.log. "
                       "Restricted sessions can use make office-observe.\n")
    write_json(PID, {"pid": child.pid, "created": psutil.Process(child.pid).create_time()})
    PID.chmod(0o600)
    print("Office started. Run make office-open to unlock its controls in your browser.")


if __name__ == "__main__":
    main()
