# Observed upstream limitations

## Code-mode asynchronous test labels

The unchanged official0.3.0 office rendered real activity correctly, but its heuristic test labels are not authoritative completion evidence. During this session, `timeout 25s make test` actually exited124 (restricted-host stall); the activity feed nevertheless showed an early “tests passed” for the wrapped pending call. The official Codex adapter recognizes text such as “Process running with session ID”, while this runtime returns a structured `session_id` inside a completed code-mode cell. It can emit a verdict before the underlying process exits.

Actual exit codes/reports are preserved: native timeout is **not a pass**; the final supported full Docker suite passed225 checks. The task ledger never completes work based on animated labels. This is an observed compatibility gap, not fabricated activity injected by SeismoAI. The published package/transcripts were not modified to hide it.

Follow-up OFFICE-002: reproduce against isolated real-format fixture shapes, then investigate an upstream-compatible fix or separately pinned local fork. Pending/running/wait/exit124/nonzero/zero results must be linked before a verdict is emitted. Do not inject synthetic events into the live office to demonstrate this. No GitHub issue or external message was sent without authorization.

Native hiring/terminal/approval behavior remains separately unverified under the current protected environment; see TEAM.md.

## Modification counts and role attribution

The actual inspector displayed Edit events but zero named files touched for this code-mode session, despite real source modifications. File-name/count extraction is therefore incomplete for this runtime. Use the source diff, scoped task ledger and checkpoint hashes to review changed files; do not treat the office's zero count as evidence of no changes.

A manually invoked genuine role status can remain on the parent display after its delegated session closes. Session-specific role attribution through a normally registered MCP client remains unverified. Native Codex nicknames, timestamps and task ownership identify the actual participants; nine staged roles do not imply nine active or uniquely named office workers. These are follow-up compatibility cases for OFFICE-002, without modifying published assets or manufacturing transcript events.
