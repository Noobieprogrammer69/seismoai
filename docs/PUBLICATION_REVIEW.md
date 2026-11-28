# GitHub preparation review —28November2026

Scope: source backup and future development, **no deployment or upload**. Atlas prepared a fresh source-only export; independent review/check outcomes are recorded below and in PROGRESS. Managed `.git` is empty/read-only (`git status` fails); existing source recovery history and original user files remain preserved. The new publication directory contains no imported Git history.

## Publication boundaries

- Include application/tests/migrations, pinned dependencies, docs, one attributed real screenshot, public scientific provenance and reusable agent templates/policies/instructions.
- Exclude all env variants except blank `.env.example`; `.codex`, `.agents`, `.aws`, `.local`, editor/private registry configs, credential key formats, databases, raw/processed/features, models/research/checkpoints/archives/backups, logs/cache/build/dependencies and experimental Office fork.
- Inventory observed a552.7MiB live SQLite database and local backups up to552.36MiB, plus scientific input/output directories totaling about3GiB excluding caches/dependencies. None is deleted, moved, modified, placed in LFS or exported by publication preparation. Source backup is not scientific artifact backup.
- All nine reusable native role templates and Office role/workflow instructions remain included. Pinned official Office package manifests and upstream MIT notice are retained; private session/ledger/auth/config stays local. Separate Office control acceptance/fork review is not falsely marked complete.
- Original/frozen QA/SCI reports remain historical evidence and may reference local ignored artifacts. A fresh clone does not contain their binaries or generated test reports; do not claim it independently reproduces those historical results.

## Security and licensing

`scripts/prepare_github.py` enumerates explicit source roots, evaluates actual Git ignore rules with disposable metadata, caps individual published files at5MiB, flags common credential patterns and verifies copy hashes. It prints only paths/line numbers for suspected values. It does not scan excluded private credential stores or upload anything. Zero heuristic findings are a bounded review result, not a guarantee of complete secret detection.

No project-wide source license was found; no license is invented. Private GitHub backup is recommended pending the owner's decision. Natural Earth public-domain assets and map/style/font/Office/EFSM notices are preserved. No downloaded geological binaries, raw catalog/product files or Street photographs are exported. One unchanged public-data overview screenshot was visually reviewed; it shows source credit and no saved personal locations. See NOTICE.md and DATA_SOURCES.md for rights boundaries. No fresh dependency advisory/network audit was run.

GitHub Actions now requires explicit manual dispatch; no push/PR automatically starts hosted compute. No hosting/provider integration is added. App/scientific inference, training and frozen competition code are unchanged. Local services are not restarted or stopped by the publication helper.

## Checks

- Four meaningful publication boundary regressions passed locally: nested/private inputs, redacted credential finding, oversized/link rejection and hash-checked non-overwriting export.
- Required full Python/lint commands and independent reviewer outcomes: see final appended evidence below / PROGRESS.md.
- No frontend source changed; the previous production build/browser acceptance remains applicable to that unchanged source. No new browser/build job is needed for Markdown/packaging.
- Final export is compared byte-for-byte against the audited source manifest and audited again from its own root before handoff. An existing destination is never overwritten.

## Handoff

Read GITHUB_SETUP.md for owner-controlled private repository creation, staging review, local commit/remote and **approval-dependent manual push**. No push was performed. RESUME.md and task boards preserve next steps. Stop new assignments at handoff; preserve blocked/backlog/review states without claiming completion of unrelated work.

## Final independent check results

Sentinel independently ran the publication boundary suite natively: **4passed in0.09s**. The final supported full Python run exited0: **242application tests passed /4Git-prerequisite packaging skips in47.864s**,246collected, zero failures/errors. The API image does not bundle Git; the four are verified separately natively, not counted as container passes. First Docker run had four missing-Git failures and is preserved as `artifacts/reports/github-python-before-git-prerequisite.xml`; native `timeout25s make test` exited124 and is not a pass. Final XML is `artifacts/reports/github-python-final.xml`. Full make lint passed; final changed Python helper/test Ruff also passed.

Independent temporary source export: zero findings,1433files/4,931,904bytes before final review/progress notes; source-manifest/copy hashes matched, copied-root CLI scan exited0, nine templates/notices retained and no Git/private/scientific state exported. The final owner export is audited after all handoff notes; its exact inventory is kept locally in `artifacts/reports/github-publication-manifest.json`, not asserted to be identical in size to the earlier temporary snapshot. [Sentinel review](agent-office/reviews/PUB-001.md) records source-bound review evidence.

## Source checkpoint compatibility

Publication's stronger editor exclusions exposed the legacy helper's explicit git-add failure. A bounded PUB-002 followup now filters candidate paths through actual ignore rules and creates the source-recovery parent directory for fresh clones. Independent Sentinel reproduced old exit1, then verified a pristine new copy succeeds, ignored fake private files stay local/untracked, and a second run is idempotent. Scoped Ruff passed; [review](agent-office/reviews/PUB-002.md) binds the final helper. No scientific code or original history was rewritten. The first valid export/manifests are preserved locally under before-checkpoint-fix names; the owner copy is refreshed and fully reverified.
