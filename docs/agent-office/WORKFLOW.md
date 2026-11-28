# Local workflow and commands

Run from the repository root with its existing Python3.13 `.venv`. SeismoAI remains at3100/8000; the office uses4747. No persistent service or automatic login startup is installed.

Current sprint: the nine native roles and Agent Office MCP are already loaded and were used directly. Resume the task ledger; do not rerun installation or start a duplicate observer merely to continue. The setup/fallback instructions below remain for environments where those capabilities are absent. Native Office Hire/approval/terminal controls still require separate acceptance.

```bash
make office-setup                 # npm ci, pinned package, scripts/optional dependencies omitted
make office-dry-run               # official installer plan, Codex only, no changes
make office-integrate-plan        # scoped setup plan, no protected changes
make team-status                  # idempotent seed + durable local board
make team-next                    # inspect next eligible task; does not spend model usage
make team-pause                   # pause NEW assignments; running work is not killed
make team-resume                  # reconcile proven-stale CLI ownership, unpause; no restart
make team-review TASK=DATA-001    # append-only task history
```

Native operation from the user's writable local terminal:

```bash
make office-observer-stop         # release4747 if the fallback observer is running
make office                      # starts only this project's native office process
make office-open                 # upstream one-time browser unlock; never paste its link publicly
make office-status
make office-doctor
make office-stop                 # signals only the recorded matching native office process
```

This coding session blocks a native listener and writes to `.codex`/user Codex config. Its verified fallback is:

```bash
make office-observe
make office-observer-status
# Open http://127.0.0.1:4747 ; monitoring only, controls intentionally off
make office-observer-stop
```

The fallback needs Docker on Linux, uses host networking solely to bind the server to127.0.0.1, mounts existing transcripts readonly and **does not mount auth/config or the Docker socket**. The Node image does not contain Codex, so do not claim it can launch agents. Native and observer should not run together. The upstream CLI can choose a later port if4747 is busy; inspect its actual log/port rather than assuming the URL.

## Installing the scoped Codex integration

From the user's writable terminal, after reviewing the plan:

```bash
make office-integrate-codex
```

The helper checks write access first, privately backs up existing config/skill, invokes the official installer with `--agents codex`, uses supported `codex mcp add --env AGENT_OFFICE_HOME=...` to point the official server at this project's private state, and copies only the nine project agent templates, backing up conflicting definitions. No global package, unrelated AI app, service, credential or permission change. This apply path was not exercised in the original protected session. The later Atlas sprint verified all nine roles installed/exposed; do not reinstall them merely to resume. Restart Codex only after a future authorized installation change. `make team-install-plan` previews just the role files; `make team-install-codex` applies only those files.

Start an interactive Atlas session through the upstream Hire dialog (Codex, local project, default permissions) or your ordinary Codex terminal with the prompt: “Read AGENTS.md, PROGRESS.md and docs/agent-office/roles/atlas.md; coordinate the existing task board, one specialist at a time.” Native chat-mode approval controls are provided by upstream but still need local verification. Never choose bypass permissions, import API keys, connect a sandbox, or copy sign-ins remotely.

## One controlled assignment

Task seeds live in `configs/agent-office/tasks.json`; durable working state is `.local/agent-office/team.sqlite3`. Seeds never reset an existing task. SQLite immediate transactions serialize claims, dependency checks and overlapping path checks. Parent/child directory scopes overlap; scope paths resolve inside the project and exclude protected credential/config directories. File ownership is coordination, not an OS sandbox. Existing Codex security remains authoritative.

```bash
.venv/bin/python -m scripts.team prompt DATA-001
.venv/bin/python -m scripts.team claim DATA-001 --by nexus
.venv/bin/python -m scripts.team update DATA-001 --by nexus --status 'In progress' --evidence 'Actual command and outcome'
.venv/bin/python -m scripts.team update DATA-001 --by nexus --status 'Under review' --evidence 'Changed files and actual tests'
.venv/bin/python -m scripts.team review DATA-001 --by sentinel --evidence docs/agent-office/reviews/DATA-001.md
.venv/bin/python -m scripts.team update DATA-001 --by atlas --status Completed --evidence 'Independent review and integration evidence'
```

The reviewer must differ from the owner; evidence must exist, its hash is journaled, and Atlas integrates after review. A newer handoff invalidates old approvals. Use `--reject` to block a failed review. Evidence is human/agent review evidence, not proof enforced by a cryptographic trust system; same-user processes can access the local database. Never approve a document containing only unverified claims.

`make team-run TASK=...` launches **one** eligible Codex CLI task after resource and existing ChatGPT-login checks. It inherits current permissions/provider/security, disables recursive subagents for that worker, supplies the official MCP through supported invocation overrides, and records private stdout/stderr and prompt. Nonzero CLI exit is failure, not completion. No Codex SDK, API key or separate billing. This launcher is implemented but actual model execution is blocked by readonly app-server initialization here; the demonstrated development task used real native delegation from the existing session. `make team-stop TASK=...` signals only a matching owned CLI process group; externally delegated sessions must be interrupted in their original Codex interface.

Create a new task using `.venv/bin/python -m scripts.team create --file configs/agent-office/my-task.json`. Required schema is illustrated by the seeds. Do not assign overlapping files, run multiple heavy jobs, or tune repeatedly on the inspected final test. No task is auto-promoted to Completed after a worker exits.
