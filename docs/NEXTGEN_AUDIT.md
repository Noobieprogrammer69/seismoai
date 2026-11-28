# Next-generation application audit — 28 November 2026

This audit builds on the tested Global and fault-coverage milestones. The existing application is retained. New work is delivered as complete vertical slices, with results recorded in PROGRESS.md rather than inferred from the existence of components.

| Capability | Classification | Evidence / next action |
|---|---|---|
| MapLibre globe, flat projection, attributed basemaps, theme/camera/selection preservation | Complete and previously verified | 22 rendered checks at the preceding milestone; reuse this renderer, verify again after changes |
| Global USGS history and recent synchronization | Implemented and verified; coverage unequal | 162 hash-verified partitions, 57 annual Parquet files; indexed bounded queries, no completeness assumption from M4.5 acquisition |
| GEM mapped faults, dedicated Philippines constituent, PB2002 and optional EFSM20 | Implemented and verified; geographically incomplete | Original geometry/hashes retained; model edges remain separate from surface traces and proximity |
| Forecast archive, competition and revision-aware verification | Implemented and verified; prospective evidence pending | Four original issues and frozen protocol preserved; do not rewrite or prematurely score outcomes |
| RF/ML/GRU/LSTM/TCN and restricted ETAS/NPP | Computationally tested, scientifically experimental | Prior candidates did not beat corrected RF. Reproduce saved calibrated RF inference and scores before any candidate work |
| Catalog quality | Implemented but incomplete scientific validation | MAXC and coverage diagnostics are descriptive; publication-time, network-change and magnitude harmonization uncertainties remain |
| Event investigation | Incomplete | Basic records and geographic context work; official product metadata and local revision histories missing |
| Surface/geology/forecast/replay/depth tools | Working but fragmented/duplicated | Independent map instances on separate routes; consolidate modes into one persistent Explorer map |
| Layer manager | Working but incomplete | Toggles/opacity/attribution exist; named reusable/user presets and coherent mode coordination missing |
| Underground | Functional observed 2D section; incomplete geology | Actual depth and geodesic corridor work. No acquired Slab2 or measured underground fault planes |
| Hazard/scenario laboratory | Missing | No validated GMPE or licensed published hazard layer; do not expose decorative simulations |
| Waveform | Minimal optional acquisition module; no workbench | No trained/evaluated picking workbench; independent of advance forecasting |
| Grounded assistant | Functional but context-limited | Deterministic bounded queries/templates; selected workspace context not yet integrated |
| Research orchestration | Partial | Existing jobs, locks, checkpoints and resource gates work; governed automated experiment queue is missing |
| Notes/projects and analytical comparison | Missing | Local reproducible workspace snapshots and same-renderer comparison remain next slices |
| Navigation | Unnecessarily sprawling | Preserve old routes; make Explorer modes primary and keep specialist analyses accessible without duplicating their data |

## Ordered implementation

1. Protect and reproduce reference inference/metrics, inspect source/state/resources and capture the existing rendered Explorer.
2. Extend the existing Explorer with coordinated Surface, Geology, Underground, Forecast and Historical modes, one persistent MapLibre renderer, preserved camera/selection/filters, reusable layer presets and bounded real-data timelines/sections. No unimplemented Hazard mode.
3. Add bounded, cached official USGS product metadata, actual local source revision timelines and structured event explanations. Preserve observed acquisition times separately from product publication/update times.
4. Record/test each slice, then extend local research snapshots, source-backed comparisons and context-aware deterministic assistance as resources permit.
5. Independent aftershock-sequence evaluation, catalog support gates and governed experiment scheduling follow. Do not change frozen competition inference. New public model promotion requires explicit user approval.
6. Acquire/review suitable published hazard and Slab2 subsets, isolated GMPE/phase-picking experiments, and independently evaluated regional extensions only after their scientific/source acceptance checks.

## Resource and recovery baseline

Initial host snapshot: 7,619 MiB RAM, 1,798 MiB available, 2,040 MiB swap used, 119 GiB free disk. This is not peak usage or a shutdown diagnosis. Services initially stopped; existing images are started without reinstalling/retraining. Use two research threads and sequential heavy builds/training/browser tests. Do not change OS settings or thermal protections. Source history starts from fc6cb54 in artifacts/recovery/source.git; managed .git is preserved.

The browser connection has no available browser after documented discovery. Use the established repository software-rendered Chromium tests for actual rendering, screenshots and interaction checks. No paid services or external notifications.

## Implemented milestone

- **One coordinated Earth Explorer:** Surface, Geology, Underground, Forecast and Historical modes retain the existing native MapLibre renderer, geographic provider, globe/flat projection, filters, camera and underlying event selection. No unimplemented hazard or simulated terrain mode is exposed.
- **Layer studio:** reusable scientific presets and up to ten locally saved custom presets control existing real layers, colors and opacity. Source attribution and local/global fault-inventory separation remain.
- **Observed history and depth:** isolated playback state, actual recorded timestamps, cutoff-relative event ages, preserved unchanged activity chart, real geodesic cross-section selection/depth chart and explicit pending-input context. A selected future event is retained but not drawn until revealed. CSV/GeoJSON follow the displayed subset. This is not historical forecast examination.
- **Event intelligence:** structured event story, actual bounded ComCat product metadata and official file links, named contributors, local origin revisions and deep links such as `/map?event=us6000jllz`. Product update/acquisition/origin times are separate. No invented OAF, automatic content download or causative fault assignment.
- **Navigation:** eight workspace groups with specialist tools disclosed on demand; Ctrl/Cmd K searches implemented destinations. Original routes remain functional. Themes, readable fonts, local saved locations and map controls are retained.
- **Scientific audit:** saved calibrated RF inference reproduced across2,736 held-out rows; Brier0.08268709481003933 and all11 saved model metric comparisons reproduced with documented floating-point conventions. No retraining, promotion or new independent evidence.
- **Aftershock development evidence:** five fixed development-period sequences,64 recursive frozen-ETAS catalogs each, three nested windows and WGS84 radius counts; checkpoint reuse verified. One-day Brier is worse than background; three/seven-day scores are better in this small sample. Count errors remain large. **Insufficient evidence of forecasting improvement.** The RF contract is not misused to manufacture a joint radius comparison.

Actual ComCat acquisition:90,716bytes,15 product types for2023 Türkiye M7.8. Existing global history, GEM/PH/EFSM inventories, model artifacts and immutable competition remain preserved. DATA_SOURCES.md and EXPERIMENTS.md contain the exact dates, hashes, protocol and measured scores. No new Earth renderer, paid service or required dependency was installed.

## Scientific and product work remaining

1. Build checksum/versioned local research projects and context-aware deterministic Copilot around current queries; then a single-renderer comparison slice. No arbitrary SQL or paid LLM requirement.
2. Improve independent sequence testing, immediate post-mainshock catalog support and parameter uncertainty under a **new** research identity. Do not change frozen competition inference. Larger samples and prospective outcomes are necessary; current five-case development scores do not authorize promotion.
3. Complete a governed resource-bounded experiment queue with predefined research questions and untouched evaluation data. A new public model requires user approval, not merely favorable development scores.
4. Review published hazard licensing and acquire a bounded validated Slab2 subset before exposing those layers. Ground-motion scenarios require an appropriate verified GMPE and uncertainty contract, not decorative circles.
5. Waveform picking, bounded3D underground geometry, full forecasting examination, three validated execution profiles and independently evaluated additional regions remain incomplete. Existing optional waveform acquisition is not a tested picking workbench.

## Startup, verification and interruption recovery

```bash
# Existing built application; no dataset redownload or model retraining:
docker compose --profile worker up -d --wait api web worker
# http://localhost:3100 ; API http://localhost:8000/docs

# Rebuild changed source in sequence:
docker compose build api
docker compose build web
docker compose build worker
docker compose build e2e
docker compose --profile worker up -d --wait api web worker

make lint
# Native make test stalls in this managed host's async/socket restrictions.
# Supported complete Python verification:
docker compose run --rm --no-deps --volume /home/jover/seismicAi:/workspace --workdir /workspace api python -m pytest -q
docker compose run --rm --no-deps e2e npm run test:e2e

# Protected-state and reproducible numerical checks:
.venv/bin/python scripts/validate_global_integrity.py
.venv/bin/python scripts/audit_nextgen.py
docker compose run --rm --no-deps --volume /home/jover/seismicAi:/workspace --workdir /workspace api python scripts/validate_nextgen.py

# Completed case stages are reused with matching identities:
.venv/bin/python scripts/run_aftershock_benchmark.py --repeats 64 --max-sequences 6
.venv/bin/python scripts/checkpoint_source.py "Verified next-generation source milestone"
```

Do not alter an issued forecast/window, frozen inference code or saved original models to resume. Latest source history is in `artifacts/recovery/source.git`; original managed `.git` remains unchanged. Product raw snapshots and receipts, original data partitions, benchmark per-case stages and prior valid checkpoints remain available. Do not rerun an acquisition or fit merely because the session restarts. PROGRESS.md and `artifacts/reports/nextgen-validation.json` record final verification outcomes when completed; preserved earlier failed reports explain fixes rather than disappearing from the record.


## Final verification

The delivered milestone passes **131 Python tests**, **26/26 browser checks** (303.791seconds, zero skips/failures/flakes), Ruff/ESLint/TypeScript and production builds. Supported Docker testing is required on this managed host; native `make test` times out in the known async/socket restriction. Final global, event light/dark and underground screenshots were inspected. Initial full rendered run25/26 exposed a real map-height regression; redundant description space was removed and the original assertion now passes. Earlier failures remain in separate reports.

Eight live API routes plus unknown-event404 pass. SQLite integrity, all29,245 original IDs, four original forecast digests/payloads,19 protected model/experiment hashes,162 historical partition hashes and original geological hashes are preserved. Snapshot:309,695 events/310,269 source representations, one competition protocol/window,zero verification records. No new retraining, model promotion, global forecast validation or statistically meaningful improvement. Evidence: `artifacts/reports/nextgen-validation.json` and linked reports; before/after images `nextgen-before-explorer.png` / `nextgen-after-explorer.png`.

The aftershock development run recorded0.683132seconds after initial loading and238MiB final process RSS; five completed case checkpoints resume. Final host snapshot2,094MiB available RAM/4,384MiB swap used/117.38GiB free disk, not peak measurements or a shutdown diagnosis. Browser/build work used sequential heavy jobs, bounded containers and one software-rendered browser worker. Public notifications remain disabled.
