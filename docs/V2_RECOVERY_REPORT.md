# SeismoAI V2 recovery and implementation report

## V2 recovered experiment — v2-20261126T101650-9d6f32

The completed run survived the shutdown and was hash-checked and reloaded; it was **not retrained during recovery**. Frozen USGS catalog: 29,237 records. Reporting-delay-aware partitions contain 8,136 training, 1,344 calibration, 1,344 selection and 2,736 test cell-windows. The test has 114 weekly windows and 425 positives. Both RF variants use the same corrected partitions/catalog/hyperparameters; only the added features differ.

| Candidate | Test Brier ↓ | Log loss ↓ |
|---|---:|---:|
| historical_frequency | 0.086593 | 0.270600 |
| stationary_poisson | 0.089170 | 0.276765 |
| smoothed_poisson | 0.092550 | 0.307337 |
| recent_rate_mixture | 0.085388 | 0.267449 |
| random_forest_reference | 0.082687 | 0.263006 |
| random_forest_enriched | 0.083056 | 0.263266 |
| poisson_residual | 0.086490 | 0.273081 |
| negative_binomial | 0.088757 | 0.275488 |
| gru | 0.085392 | 0.271953 |
| regional_etas | 0.086010 | 0.269749 |
| recurrent_point_process | 0.099205 | 0.323362 |

No upgraded candidate beat the corrected RF reference (Brier 0.082687). Enriched RF was validation-selected but its test Brier worsened to 0.083056; paired improvement interval versus reference is [-0.001345, 0.000623]. GRU and the recurrent point process did not demonstrate an improvement over the reference. **No statistically meaningful forecasting improvement over the existing corrected RF reference was established.** The active legacy ensemble remains unchanged; original unpurged-boundary scores must not be interpreted as directly comparable fresh evidence.

Regional ETAS converged using 1,261 training events / 533,298 parent pairs (12.66 s fitting). Forecast simulation includes secondary generations, with 128 conditional catalogs per selection/test window. ETAS Brier improves on stationary Poisson's point estimate, but is worse than RF. Its fixed empirical background, Gaussian spatial kernel, finite memory/boundaries, mixed marks and unmodeled completeness remain substantial limits.

Actual lightweight event-process GRU: 973 parameters, seven epochs, 0.681 s fitting. Aggregate-feature GRU: 1,601 parameters, 12 epochs, 1.470 s. Total run 100.158 s including a bounded California protocol probe; ending RSS 572.3 MiB, not peak. Ending memory does not establish maximum hardware demand.

EarthquakeNPP ComCat probe uses 92,263 downloaded real USGS benchmark records, with a shortened 1997–1998 fit and nine weekly 2007 evaluation windows. Neural Brier 0.133965; regional ETAS 0.108573. Both differ from the paper's architectures/protocol, so **this is not reproduction of published scores**. The California data are separate from the Philippine catalog. The first 1995–1998 attempt exceeded the declared parent-pair budget; a subsequent serialization failure was fixed (NumPy integer in the fit report). Those failed logs/checkpoints are preserved.

Only M4.5+/7-day/3° has this completed comparative experiment. New horizon/threshold controls show unavailable or insufficient-evidence states. No final-test tuning or automatic promotion occurred.

## Recovered state and reliability
SQLite integrity and foreign keys pass. All source JSON, catalog/sample Parquet, active artifact checksum, forecast payload hashes and trusted local Torch/joblib loads pass. Existing catalog remains 29,242 records as of recovery inspection. No valid datasets were downloaded again and no completed real model was retrained. Old failed research directories remain preserved.

Previous boot stopped at 18:24:38 HKT; the kernel recorded NVIDIA `NV_ERR_NO_MEMORY` at 18:24:05. No confirmed power-off cause or thermal emergency was established. Earlier fs-verity warnings are recorded in the OS log; no checked SeismoAI artifact was found corrupt. No OS, driver, swap or thermal setting was changed.

New saves use a same-directory temporary file, fsync and atomic replacement. Feature generations commit through one metadata pointer. USGS finalized partitions verify local raw hashes and can restore records from local responses. New supervised training runs save completed model stages with checksums, persistent run state and resource snapshots. Neural checkpoints retain optimizer/scheduler/best weights, loader/Torch RNG and one previous epoch; changed input identities are rejected. Startup marks dead queued/running jobs interrupted, without automatically repeating expensive training. CLI/admin/scheduler jobs share a file lock; heavy jobs have RAM/RSS/disk gates.

The managed `.git` mount is empty and read-only; normal history and diffs are unavailable. Pre-edit source is preserved in artifacts/recovery/source-before-recovery.tar.gz with a SHA-256 inventory. The source-only checkpoint helper uses separate metadata at artifacts/recovery/source.git; it never resets or stages in the managed .git.

## Implemented V2 interfaces
Readable semantic type scale and Comfortable/Compact/Large density; persistent Light/Dark/System theme; automatic compatible basemap switching preserving location/selection/layers. Existing provider and actual coordinates retained. Location Intelligence queries great-circle radius observations, recorded history, magnitude distributions, distances and station epochs; saved locations and JSON/GeoJSON exports. Historical replay uses actual origins and bounded filters. Forecast engine audit shows recorded negative results and real training curves. Forecast journal/performance separate retrospective results from future prospective evidence. Map distance measurement and attributed PNG export use real map geography.

## Remaining research
Independent prospective skill requires future completed windows. No validated joint-radius forecast, multi-horizon/magnitude engine, regional completeness proof, full EarthquakeNPP reproduction, deformation covariates, fault geometry, validated ground-motion simulator, advanced waveform picking, official pyCSEP integration, automatic ETAS optimizer/NPP checkpoint resumption, or validated new hybrid improvement is claimed. Full PostGIS and broader accessibility/performance audits remain pending. Research families beyond the measured models are not decorative implementations.

## Resume
```bash
# Build sequentially; keep other heavy tasks stopped
docker compose build api
docker compose build web
docker compose build worker
docker compose --profile worker up -d --wait api web worker
# http://localhost:3100 ; API http://localhost:8000/docs
make lint
make test-docker
# Reload the already completed V2 run without retraining
.venv/bin/python -m seismoai.cli research-v2 --resume --version v2-20261126T101650-9d6f32
# New-format interrupted main training runs only, using the original features/config/mode
.venv/bin/python -m seismoai.cli train --mode all --resume --version RUN_VERSION
# Source-only local checkpoint, excludes secrets/datasets/model binaries
make checkpoint
```
Legacy completed research/checkpoints remain readable. Legacy partial ETAS/NPP experiments have no full resume manifest; do not present them as automatically resumable. If resource gates stop a run, retain its directory and close other workloads before resuming. Do not disable OS protections.

## Final recovery additions
- Forecast JSON exports now use atomic create without overwrite; startup can restore interrupted exports from a verified immutable database record, preserving damaged copies for inspection. Forecast catalog snapshots are verified and committed atomically too.
- Dead database ingestion jobs are marked interrupted only while the shared worker lock is free. Scheduler heartbeat writes are bounded to 30 seconds; overdue heartbeats are shown honestly as stopped-or-busy rather than live.
- Equal-update USGS feed payloads cannot erase richer catalog uncertainties; all source representations are retained. Cached local partition replay retains acquisition timestamps separately from processing time.
- Existing EarthquakeNPP files are checked against their stored checksum and reused without a new download or rewritten acquisition time. Resource limits are forwarded to API/worker through Compose.

## Final verification — 2026-11-26
- **76 Python tests passed in 10.86 s**; Ruff, ESLint, TypeScript and sequential production builds pass. **11 complete Playwright checks passed in 52.9 s** with software rendering; final PNG attribution wrapping gets a separate targeted recheck. Screenshots: artifacts/reports/v2-*.png and v2-before/.
- SQLite integrity remains OK at migration 0004; 29,242 events, 29,295 source records and four immutable forecasts. Incremental USGS sync inspected six updates, reconciled three preferred rows and inserted zero duplicate events. Equal-update feed/query representations now retain the richer canonical uncertainty fields.
- Actual new forecast 411b9386000145fca726a6e97e5b8b59: issued 2026-11-26T14:38:35Z, valid from 14:43:33Z, input cutoff 2026-11-25T14:43:33Z, 24 cells, seven days/M4.5+. Counts/probabilities are coherent and per-cell baseline comparisons are included. Original forecasts were not rewritten.
- Completed V2 artifacts were reloaded without training; active model remains 20261126T140435-189f16 with matching checksum. No upgraded candidate demonstrated an improvement over corrected RF. Prospective skill remains insufficient evidence.
- Final validation record: artifacts/reports/v2-recovery-validation.json. Online backup: artifacts/backup-20261126T141532.db. Source checkpoint metadata: artifacts/recovery/source.git; initial pre-edit tar/hash inventory is also preserved.
- Resource snapshot after serial work: 2.85 GiB available RAM, 2.95 GiB swap used, 120 GiB free disk. These are snapshots, not peak resource measurements. Shutdown cause remains unconfirmed. No OS/driver/thermal setting changed.

### Continue from this milestone
Services are being left running at http://localhost:3100 (web), http://localhost:8000/docs (API), with the local sync worker. After reboot: `docker compose --profile worker up -d --wait api web worker`. Build source changes sequentially: api, then web, then worker. `make lint`; `make test-docker`; browser tests require `docker compose build e2e` followed by `docker compose run --rm --no-deps e2e`. Use `make checkpoint` for source-only local Git milestones.

Do not redownload valid existing catalogs or retrain v2-20261126T101650-9d6f32. Inspect `/upgrade`, `/location`, `/replay`, `/journal`, `/performance`. New-format incomplete main training can resume with `.venv/bin/python -m seismoai.cli train --mode all --resume --version RUN_VERSION` using original feature/config inputs. Legacy partial ETAS/NPP runs lack complete orchestration and stay preserved. Next scientific work: completeness/magnitude consistency, preregistered fresh evaluation periods, prospective disjoint windows, full ETAS/NPP replication and validated joint-radius/multi-horizon outputs. Ground-motion, deformation, fault/admin geometry and advanced waveform research remain incomplete. See docs/V2_RECOVERY_REPORT.md for exact scope/results.

Final handoff confirmed: 76 Python tests / 11 full browser checks pass; the final attributed PNG export passed its additional targeted check (4.2 s) and was visually inspected. API/web/worker are running. Completed V2 model reload succeeded without fitting. Core API endpoints remain HTTP 200. Final source checkpoint is recorded in the separate recovery Git history. No further heavy job is running. Advanced unsupported research remains explicit in the report.
