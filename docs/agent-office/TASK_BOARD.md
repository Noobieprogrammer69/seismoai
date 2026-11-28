# Task board

Authoritative working state: `.local/agent-office/team.sqlite3`; run `make team-status` for current status. This source document records the milestone, not a second independently editable queue. Each task stores ID/title/description/role/priority/status/dependencies/scope/acceptance/docs/tests/limitations/update time; append-only history stores claim/progress/review evidence and its digest.

Initial audited backlog:

|ID|Role|Purpose|
|---|---|---|
|OFFICE-001|Atlas|Official local office, private roles and recoverable coordination|
|DATA-001|Nexus|Fix filename-only reuse of Street verification checkpoints|
|QA-001|Sentinel|Independent task-ledger and DATA-001 verification|
|GEO-001|Terra|Render/test implemented two-capture Street comparison|
|UI-001|Pixel|Review actual panel readability and comparison controls|
|API-001|Core|Audit geographic API bounds and failure recovery|
|ML-001|Neural|Read-only corrected Random Forest reference reproduction|
|SCI-001|Seismo|Independent aftershock protocol requirements|
|OPS-001|Forge|Resource budgets, owned stop and recovery validation|
|OFFICE-002|Forge|Upstream pending-code-mode verdict compatibility; see UPSTREAM_ISSUES.md|

The original *-001 specialist audits remain historical backlog entries; the owner-authorized sprint uses the narrow *-002 and subsequent tasks below. These are not nine simultaneous office workers. Existing Street imagery, globe, geodesic distances, historical catalog and trained models are preserved. Authenticated Mapillary remains unavailable without the user's own public token; no new ticket claims that functionality is broken merely because a token is absent.

Statuses: Backlog, Ready, Assigned, In progress, Blocked, Under review, Testing, Completed, Failed, Requires user approval. Only verified, independently reviewed tasks may complete. Protected native configuration/control testing remains explicit incomplete scope even if the observer and a development task pass.

Milestone evidence: DATA-001 was implemented by Nexus and independently reviewed by Sentinel; Atlas reran the full225-check suite and lint before integration. QA-001 covers independent coordination/recovery tests and Atlas review. OFFICE-001 records the earlier protected setup blocker; all nine roles are now installed/exposed and match staged hashes. The remaining blocker is separate Office Hire/terminal/approval acceptance. Current completion timestamps and immutable review evidence are in the runtime ledger; [MILESTONE.md](MILESTONE.md) records the delivered scope and continuation.

Product sprint continuation: [SPRINT_20261128.md](SPRINT_20261128.md) records the actual rendered audit and five priorities. API-002 (Core, future-origin exclusion in saved-location observations) and UI-002 (Pixel, map footer/source attribution overlap) have narrow source scopes in their separate config JSONs. OFFICE-002 is preserved in independent review; its status is not app-feature completion. Actual native Core path `/root/core_location` was launched after the implementation gate cleared. One new specialist executes at a time; Sentinel and scientific reviews must match the final source before Atlas integrates. Native role availability is now verified, while Office Hire/control acceptance remains unverified.

The eight actual specialist paths and review links are recorded in the sprint report. Implementations: API-002 observation cutoff, OPS-003 automatic-fitting guard, UI-002 attribution, UI-003 archive recovery/Region readiness, API-004 applied overview minimum, UI-005 truthful overview labels. UI-004 corrects browser data-readiness semantics. ML-002, GEO-002, DATA-002, OPS-002 and SCI-002/003 hold source/reproduction reviews. QA-002 independently verifies the final combined result. Both full browser failures are preserved. Final242Python/39browser/lint/build gates passed; Sentinel13 approvals plus Atlas independent QA review completed14 scoped tasks. OPS-004 is Blocked on actual RAM before restoring the built reviewed worker. API-003 remains the next code task. On restart consult the ledger, not this snapshot.

## Publication-only owner scope

PUB-001 is the bounded GitHub source-preparation assignment (Atlas implementation, Sentinel independent review). Read GITHUB_SETUP.md for actual reviewed files and owner-controlled upload steps. No deployment/push/training/new development task is authorized. New assignments are paused; all previous blocked/backlog/review states are preserved. At final handoff all specialist execution ends; future work requires an owner request. See PROGRESS.md/docs/PUBLICATION_REVIEW.md for final outcome rather than treating task seeds as live completion.

PUB-001 final handoff: source preparation independently approved by Sentinel,242application checks passed in Docker plus4publication checks passed natively (four explicit Git-prerequisite skips in the API image). Atlas verifies the final owner export bytes and records runtime integration. No push/deployment. All specialists idle; assignments paused. See docs/PUBLICATION_REVIEW.md and GITHUB_SETUP.md. Existing blocked/backlog/review entries remain unchanged.

PUB-002: necessary publication checkpoint compatibility followup independently approved and integration checked. No product scope expansion; all specialists finished and new assignments remain paused. Original OPS-004/Office blockers and backlog remain as recorded.
