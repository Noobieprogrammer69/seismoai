# Recovery and continuation

Read PROGRESS.md, this directory and the existing scientific handoffs first. Inspect source-only Git status/diff before editing. Keep `.local/agent-office` (private ledger/logs/config backups), scientific raw data, SQLite catalog, checkpoint/model binaries and provider stage evidence. These are intentionally not source-control payloads.

```bash
cd /home/jover/seismicAi
make team-status
make team-review TASK=DATA-001
make office-status
docker compose -f infrastructure/agent-office.compose.yml -p seismoai-office ps
# Restart readonly monitoring only if absent:
docker compose -f infrastructure/agent-office.compose.yml -p seismoai-office up -d
```

Check actual sessions/processes and task history before changing ownership. A native delegated task has no local launcher PID; verify it in Codex/Office. A failed `team-run` keeps private stderr/events. If a prior worker stopped, Atlas records the interruption and returns only that task to Ready with exact evidence. `make team-resume` checks recorded CLI boot/PID-namespace/process identities. A proven rebooted, exited or reused process is reconciled into Blocked with its role/history preserved; live, unknown, cross-namespace or surviving-child ownership stays intact. It never relaunches a session or marks work complete. Do not automatically reclaim stale tasks based solely on elapsed time.

For a native CLI session that recorded a thread ID, use the installed `codex exec resume --help` and resume that ID in the original security context; confirm its data/config identities first. Native CLI execution/resume is not verified within this protected session. Never regenerate history or manufacture a completed task to conceal an interruption.

The official scoped installer has `uninstall --agents codex`; review its `--dry-run` before removing anything. Keep private backups and remove only integration-owned files. Do not restore a whole old user config over unrelated newer changes. No persistent background service was installed.

Verification:

```bash
make lint
timeout 25s make test
# Established supported fallback for restricted-host async/socket stalls:
docker compose run --rm --no-deps --volume "$PWD:/workspace" --workdir /workspace api python -m pytest -q
docker compose -f infrastructure/agent-office.compose.yml -p seismoai-office run --rm --no-deps verify
.venv/bin/python scripts/validate_global_integrity.py
.venv/bin/python scripts/checkpoint_source.py "Verified local Agent Office milestone"
```

Do not run public provider `--refresh` or train models merely to test recovery. An old filename-only Street verification report is historical evidence, not a hash-verified resumable checkpoint. Read the new verification error and preserve the old files; an explicit refresh is a separate budgeted action. Current documents must record actual final test results before this milestone is treated as verified.
