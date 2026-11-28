# Agent Office milestone — 28 November 2026

## Delivered and verified

The official [bas3line/agent-office](https://github.com/bas3line/agent-office) release **theagentoffice@0.3.0** is installed separately from SeismoAI, pinned by package lock and upstream identity. Its unmodified animated office runs at **http://127.0.0.1:4747** in a private, resource-capped readonly observer. It reads actual local Codex session transcripts; demo mode and remote controls are disabled. No replacement animation, fake employees or manufactured activity was created.

Actual parent and native delegated Codex sessions appeared in the browser, including commands, edit activity, failures, completion and subagent nicknames. Desktop/laptop screenshots and an opened activity inspector were captured and visually inspected. Native nicknames are assigned by Codex, rather than fabricated nine-role identities. Official MCP initialization/tool schemas were checked for status, peers, shout, celebrate and flip; genuine status/shout calls were used. This verifies monitoring and real delegation from the existing session, not full native session control.

Nine reusable role instructions and supported standalone TOML templates are provided for Atlas, Pixel, Core, Terra, Nexus, Neural, Seismo, Sentinel and Forge. The project AGENTS.md remains the shared scientific/security authority. Current CLI0.160.0 reports stable native multi-agent support and an existing ChatGPT login. The staged roles have TOML syntax validation; their native installation/discovery is pending the protected-directory step below.

The private SQLite task board provides transactional exclusive claims, dependencies, scoped ownership, one active specialist by default, append-only history, independent source/evidence-bound reviews, explicit scientific review requirements and Atlas integration. Source changes after approval invalidate review. Interrupted CLI jobs retain progress and role ownership; conservative boot/PID-namespace/process checks reconcile proven-stale ownership into Blocked without restarting or signalling unrelated processes. Logs, prompts, config backups and the task database remain in ignored `.local/agent-office`.

Commands, ownership, stop/pause, native setup and recovery are documented in [WORKFLOW.md](WORKFLOW.md), [RESOURCE_POLICY.md](RESOURCE_POLICY.md) and [RECOVERY.md](RECOVERY.md). No continuous autonomous loop, persistent startup service or automatic model promotion is installed.

## First real coordinated improvement

**DATA-001: Street verification checkpoint integrity**, implemented by the actual Nexus subagent, independently reviewed/tested by Sentinel, then integrated by Atlas:

- Replaced filename-only checkpoint reuse with exact query/provider/code identity, payload/file hashes and immutable atomic run stages.
- Added recovery for a valid stage written immediately before an interrupted registry update, cross-process exclusion and explicit isolated refresh behavior.
- Preserved all eight legacy stages and the original scientific manifest. Legacy evidence now fails closed before any public request; it is not silently represented as integrity-verified resumable evidence. No provider survey was repeated.
- Added 15 offline tests. Synthetic fixtures exist only in tests and were not inserted into the catalog.

**QA-001**, owned by the independent Sentinel subagent, added 65 coordination/recovery checks. These exposed real ownership/review validation gaps that Atlas corrected before integration. Both tasks are Completed in the ledger with actual evidence; OFFICE-001 remains Blocked on native setup/control verification. Other roles remain backlog/inactive. This is not nine simultaneous workers.

## Verification and resources

| Check | Actual result |
|---|---|
| Supported full Python regression | **225 passed**, 15.675s; zero failures, errors, skips or warnings |
| `make lint` | Ruff, ESLint and TypeScript passed |
| Native `timeout 25s make test` | Exit124 in restricted-host async/socket environment; **not a pass** |
| Actual Office browser | Real sessions, demo=false, readable inspector with10 actions, no page errors; desktop/laptop captures |
| Local security checks | Foreign Host rejected403; disabled control endpoint404; actual listener only127.0.0.1:4747 |
| Office container | 384MiB/0.5CPU cap; measured peak136,265,728bytes; zero OOM/oom_kill |
| Software-browser container | 768MiB/twoCPU cap; final peak652,824,576bytes; zero OOM/oom_kill |
| Isolated Office dependency audit | Zero reported vulnerabilities at this check; not a general security guarantee |
| Final machine snapshot | 7,619MiB RAM, 2,139MiB available, 3,990MiB swap used, 114.99GiB free disk |

These container peaks and machine snapshots are scoped measurements, not a diagnosis of the earlier shutdown. No model training, heavy ingestion or production build ran with browser checks. SeismoAI UI/prod dependencies were unchanged, so a new application production build was unnecessary. Existing API/web/worker services remained healthy. The office is developer tooling, excluded from production build contexts.

Machine-readable evidence: `artifacts/reports/agent-office-integration.json`, `agent-office-python-final.xml`, `agent-office-browser.json`, `agent-office-resources.json`, `agent-office-npm-audit.json` and independent review documents in [reviews](reviews). Screenshots: `artifacts/reports/agent-office-desktop.png`, `agent-office-laptop.png`, `agent-office-inspector.png`. Earlier timeout/failed and intermediate evidence was preserved.

## Scientific state preserved

The integrity audit recorded SQLiteOK,309,750 earthquake events/310,376 source representations at its snapshot, origin coverage1901-11-25 through2026-11-28T07:10:48.993UTC. All29,245 protected original event IDs, four issued forecast payloads/digests,19 model/experiment files,162 historical raw partitions,57 annual Parquet files and original geological hashes were preserved. Routine feed updates may legitimately increase counts or revise preferred observations. Acquisition coverage is not a catalog-completeness claim.

The corrected Random Forest reference and saved evaluation results remain unchanged; earlier exploratory evidence reported Brier0.08268709481003933. The active legacy bundle remains separate from that reference. No new model was fitted/promoted, no forecast was issued, and **no forecasting improvement was demonstrated by this development-tooling milestone**. No additional scientific dataset was acquired. Existing geographic, Street, forecasting and competition systems remain in place.

## Explicit incomplete scope

This coding session cannot write protected user/project Codex configuration or skill directories. Its native listener returns EPERM; a separate Codex CLI probe failed during readonly app-server initialization before inference. Therefore permanent MCP/role registration, native Hire/prompt/terminal/approval controls, and the local `team-run` model-execution path are **not verified here**. The supported apply helper is prepared with Codex-only scope and private backups, but has not been executed against protected configuration. Existing config bytes are unchanged; authentication files were never copied.

The verified fallback mounts only actual session transcripts readonly, the pinned package readonly and private office state. No Codex auth/config or Docker socket is mounted. It cannot hire agents because its image contains no Codex CLI and control is deliberately off. The task board is CLI/docs based, not embedded into the upstream UI. Native role-specific MCP attribution still needs verification. [UPSTREAM_ISSUES.md](UPSTREAM_ISSUES.md) records premature code-mode test labels, incomplete named-file counts and stale manual role status attribution; actual exit codes/reports/source diffs are authoritative.

Managed `.git` is readonly; existing source-only history is used instead of destructive Git operations or unsupported worktrees. No push or external message occurred. No paid API, cloud agent, sandbox, API credential, OS change, permission bypass, startup service or external transcript upload was introduced. Existing Codex agents consume the user's existing Codex usage allowance; more concurrent sessions can consume it faster.

## Exact continuation

The readonly office is already running. To inspect/stop/restart it from a normal local terminal:

```bash
cd /home/jover/seismicAi
make office-observer-status
# Open http://127.0.0.1:4747
make team-status
make team-review TASK=DATA-001
make team-review TASK=QA-001
make office-observer-stop
make office-observe
```

In this managed coding session, Make's nested Docker invocation was denied by command policy; the tested direct equivalent is:

```bash
docker compose -f infrastructure/agent-office.compose.yml -p seismoai-office up -d
docker compose -f infrastructure/agent-office.compose.yml -p seismoai-office ps
docker compose -f infrastructure/agent-office.compose.yml -p seismoai-office down
```

To finish native integration **from the user's writable terminal**, with no elevation or security bypass:

```bash
cd /home/jover/seismicAi
make office-integrate-plan      # inspect Codex-only official dry-run
make office-integrate-codex     # scoped backups, official MCP/skill and nine project roles
make office-observer-stop      # release4747 before the native office
make office
make office-open                # private one-time unlock, do not share its URL
make office-doctor
# Restart Codex so it can discover installed MCP/agent definitions.
```

Then verify native detection, one safe role assignment, genuine prompt/terminal/permission handling, interruption/resume and resource usage before completing OFFICE-001. Use ordinary ChatGPT Codex login and inherited sandbox/approval settings. Do not import keys, select bypass modes or enable remote sandboxes. No separate OpenAI API key is required for the intended workflow.

For the next bounded assignment, Atlas should inspect the backlog, choose exactly one narrow task, record readiness and launch/delegate only after resource checks. Do not reopen completed DATA-001 or QA-001; create a follow-up if needed. Recover with `make team-resume` only after reading [RECOVERY.md](RECOVERY.md). Expensive work remains sequential; no automatic continuation after shutdown.

```bash
make team-next
.venv/bin/python -m scripts.team update GEO-001 --by atlas --status Ready --evidence 'Atlas inspected task scope, dependencies and current resource budget'
make team-run TASK=GEO-001       # implemented; native execution still requires verification above
make team-pause                # pauses new claims only
make team-stop TASK=GEO-001     # only its matching owned CLI; native delegates use Codex Interrupt
```

Final regression commands and source checkpoint procedure are in RECOVERY.md. No bootstrap, model retraining or legacy Street `--refresh` is needed to resume this milestone.

Verified source checkpoint: **4cdc14a** in `artifacts/recovery/source.git`; the managed `.git` remains untouched. A following documentation checkpoint records this identifier. The source checkpoint also preserves existing small provenance manifests; raw data, trained binaries, private state, credentials and installed dependencies are excluded.
