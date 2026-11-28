# SeismoAI Global implementation handoff

This is an incremental extension of the existing application. The original Philippine training artifacts, frozen experiments, real catalog and four original forecast records are preserved. Global monitoring does not establish global forecasting skill.

## Implemented vertical slices

- Native MapLibre GL JS 6.19 globe and Mercator projection, global/regional cameras, persisted projection preference, optional rotation, viewing angle, local country/place search, existing selection/layers/exports and theme controls. Responsive planetary fitting uses the available canvas. Original OpenFreeMap geography/worker retained. Scientific theme-following, dark/light and natural vector styles; actual NASA GIBS historical Blue Marble raster, native level 8. Raster poles above ±85.05° and per-pixel dates are unavailable; no live imagery or measured terrain claim.
- Worldwide recent USGS all-month feed selection M2.5+, plus budgeted count-before-query historical M4.5+ backfill configured from 1970. Persistent nonoverlapping completed partitions, raw checksums, database rehydration when restoring a backup, shared job lock, incremental recent feed revisions and year-partitioned Parquet. Regional training exports defensively retain the original regional bounds/floor. Download settings are not catalog completeness estimates.
- Global GEM author-harmonized active-fault context: 9,613 non-Bird-2003 features. Alternative source interpretations remain separate and identified. Original full-resolution traces are used for WGS84 proximity; simplified, dateline-split geometry is for display. Dedicated Philippine reference remains the same 116 segments. PB2002 has 241 boundaries and 54 polygon features; only explicitly recorded subduction classification is styled. No invented movement vectors or boundary classes.
- Country Intelligence uses actual Natural Earth land polygons (177), bounded database candidate queries/point-in-polygon filtering, intersecting geology and acquired magnitude/depth summaries. Offshore EEZ and many small islands are excluded. Not a national hazard ranking. Global forecast status remains insufficient evidence.
- Catalog Quality shows descriptive MAXC, b-value, magnitude scales, missing uncertainty fields, annual diagnostics and actual 10° sampled cells. First-seen latency means local acquisition, never provider publication latency. Thresholded samples cannot certify completeness, reconstruct network changes or establish forecast skill.
- Underground Explorer projects actual observed hypocenters onto a WGS84 geodesic section, with adjustable corridor width and explicit distance/depth axes, geographic endpoint selection and JSON export. No inferred fault planes or slab surface. Cross-section bounding candidates are capped and disclosed.
- Worldwide Aftershock Intelligence accepts acquired parent event IDs, radius/time candidate membership, magnitude/time plots and bounded Modified Omori fits. Conditional fixed-decay rate intervals and Poisson predictive intervals exclude decay-parameter/membership/catalog uncertainty. Historical first-90-day extrapolations are labeled historical. This is not a validated global ETAS forecast.
- Grounded research assistant routes supported questions to bounded scientific queries, exact geodesic fault distances, checksummed saved model results and curated explanations with sources. No external LLM, arbitrary SQL, unsupported imminent-event claim or fictional answer.
- Prospective competition freezes corrected RF, four statistical references, enriched RF, residual Poisson, NB, GRU, restricted regional ETAS and recurrent point-process artifacts. Actual inference, no refits. Immutable protocol/window/verification tables and schema migration 0005. Same M4.5+/7-day/3° Philippine targets, nonoverlapping UTC windows, archive before validity, seven-day verification allowance, catalog-versioned outcomes. Generative members simulate the reporting-delay gap plus target period and secondary generations; joint regional probabilities come from catalogs. Classifier cell probabilities are not added. No automatic promotion; minimum 26 completed weeks/50 positive cell-windows plus fresh multiplicity-aware review. No prospective winner yet.

## Original corrected comparison

Saved run `v2-20261126T101650-9d6f32`, report SHA256 `234870e3afa8fedcd75cde0ecc445a687a5bda49471a62f029797936a5745278`. Corrected RF Brier 0.08268709481003933. No upgraded candidate beat it. The already-inspected historical test is exploratory. Original active legacy ensemble `20261126T140435-189f16` is retained separately, bundle SHA256 `b421df68f8db6ec3c9e58c1734028fd62672a6dec5cb600c1a5d8229f22e6ed0`.

First competition protocol `534e6991191ea40b041a600d1b7797ff62d1c92d479bc14f2403becf06e94dd5`; issue `ebe20ebf8dd34daa934ea78121a0685b`, 11 models × 24 cells, valid 2026-11-28 00:00 UTC through 2026-12-05 00:00 UTC. Verification cannot precede expiry plus its registered reporting allowance. Data/model/code identities are archived. This is a research protocol, not registration with an external CSEP testing center.

An additional eligibility guard was archived before that window begins, in `artifacts/competition/quality-gate.json`. It leaves predictions, metrics and original protocol hashes unchanged. Verification requires a successful regional USGS synchronization within 15 minutes, matching magnitude/geographic/time scope, and its processed export; stale or missing inputs defer scoring. This is an acquisition safeguard, not certification of catalog completeness. Earliest first-window verification is December 12, 2026 UTC. There are zero completed outcomes.

## Remaining work: all ten scientific tracks

1. Catalog quality: independently validate regional/time-varying Mc, reporting delays, network changes, magnitude harmonization and source deletion reconciliation. Current MAXC is descriptive only.
2. Competition: collect prospective outcomes, independent protocol review, multiplicity-aware inference, calibrated count distributions and official pyCSEP testing. No fresh results can be manufactured before future windows finish.
3. Aftershock/ETAS: independently held-out sequences, adaptive background, richer spatial kernels, boundary/buffer sensitivity, parameter bootstrap/posterior uncertainty and external ETAS replication. Existing ETAS is a restricted regional variant with empirical background/Gaussian kernel, not EarthquakeNPP's full benchmark implementation.
4. Joint location forecasts: generative Philippine rectangular probabilities exist in the competition; evaluated custom-radius/polygon/multi-threshold/horizon support and additional regional validation remain. Do not transfer the model globally.
5. Underground: acquire/model-check USGS Slab2; optional bounded 3D hypocenter rendering, section uncertainty and focal mechanisms. Current section is actual events in 2D.
6. Ground shaking: OpenQuake-compatible isolated dependency profile and tectonically suitable GMPE validation/site data. No simulator navigation is exposed until a real model runs. No arbitrary circular shading, damage or casualty estimates.
7. Forecast replay: observation replay remains; strict as-of revision-aware historical forecast examination and independent examples remain. Never expose future revised observations as historical inputs.
8. Waveforms: existing bounded downloader/station epochs are preserved; actual waveform/spectrogram/picking workbench and SeisBench validation remain. EarthScope announces account-required data products from December 15, 2026; metadata remains anonymously accessible. Do not bypass it.
9. Hybrid/NPP: preserved actual residual/enriched/GRU/NPP negative results; full EarthquakeNPP author-architecture/protocol replication, fresh ablations and additional geological/deformation inputs remain. Do not enlarge networks in lieu of evidence.
10. Grounded assistant: implemented finite intents; broader query semantics, ambiguous-place resolution and additional independently verified references remain. It is a deterministic evidence assistant, not a general scientific language model.

ISC reviewed catalogs and GCMT NDK downloads are legitimate complementary candidates but have not been merged. Cross-provider matching/magnitude treatment/licensing must precede integration. GNSS/InSAR, local municipality geometries, global stations, terrain elevation, GPU operation and PostGIS deployment are not completed by this milestone.

## Run, recover, verify

```bash
# Reboot / existing built images
# Web http://localhost:3100 ; API http://localhost:8000/docs
docker compose --profile worker up -d --wait api web worker

# New source: build these sequentially
docker compose build api
docker compose build web
docker compose build worker
docker compose run --rm --no-deps api python -m alembic upgrade head
docker compose --profile worker up -d --wait api web worker

make global-layers              # validate/reuse pinned geometry
make global-sync                # bounded recent worldwide feed
make global-history             # default 30,000-record invocation; resumable
.venv/bin/python -m seismoai.cli global-history --start 1970 --max-records 100000
make competition-register       # reuse identical protocol, never mutate it
make competition-issue          # only due future disjoint window; no refitting
make competition-evaluate       # only expired windows + registered wait
make lint
make test
make checkpoint
```

In this managed environment, native async tests/port binding stall. Use direct Docker commands (nested `make test-docker` cannot reach this environment's socket):

```bash
docker compose run --rm --no-deps --volume /home/jover/seismicAi:/workspace --workdir /workspace api python -m pytest -q
docker compose run --rm --no-deps --volume /home/jover/seismicAi:/workspace --workdir /workspace api python scripts/validate_global.py
.venv/bin/python scripts/validate_global_integrity.py
docker compose build e2e
docker compose run --rm --no-deps e2e
```

For current source ingestion commands before rebuilding, use the same workspace mount and `python -m seismoai.cli ...`. One heavy job at a time. Shared locks reject concurrent research; retain all valid checkpoints. No expensive retraining is needed for this global interface upgrade. Atomic files and SQLite transactions preserve committed input partitions. Competition startup restores interrupted JSON exports from its immutable database rows; damaged exports are retained. Model/code changes require a new preregistration, never modification of an issued window.

Known visual/rendered results and exact data inventory are appended to PROGRESS.md and `artifacts/reports/global-validation.json` after final verification. Read those before resuming.

### Acquired data result
The historical acquisition completed its fixed 1970-01-01 to 2026-11-26T01:29:05.757712 plan: 296,966 downloaded representations, 162 partitions, 57 annual Parquet files. Combined database after this backfill: 309,655 unique event IDs /310,190 source representations; original four forecasts remain, plus one separate competition window. Later synchronization may legitimately change these counts. Early global years have far fewer cataloged M4.5 events than modern years; this is evidence to investigate observation coverage, not an assertion of equal completeness. Original Philippine origins still reach 1901; the new worldwide plan starts in 1970.

Global source classification refinement preserves all 9,613 non-Bird features, with 9,310 default fault/unclassified traces; 302 documented folds and one spreading-ridge context line remain in source and optional related-context queries. Their distances are excluded from nearest-fault results. Literal Strike-Slip is distinguished from combined oblique labels.

### Recovery/missing input behavior
A provenance manifest without its ignored processed geometry now returns an unavailable state, not zero mapped faults or a fabricated source. Re-run `make global-layers` to fetch/validate pinned raw inputs. The assistant reports an absent trained comparison instead of inventing metrics. Globe theme changes embed the existing projection before style replacement and preserve center/zoom/bearing/pitch. Final screenshots must wait for basemap completion/map idle; an earlier loading-frame image is not accepted as geographic rendering proof.

### Verified delivery — November 27, 2026

- **98 Python tests passed in 10.81 seconds** in the tested Docker runtime. `make lint` passed Ruff, ESLint and TypeScript. API, web and worker production images built successfully and the current services restarted successfully.
- **19/19 complete Playwright checks passed in 200.24 seconds**, one software-rendered Chromium worker, with no skips, retries or flaky tests. Actual globe, both themes, projection/camera/selection preservation, global fault hover/selection, natural/NASA styles, countries, quality, depth sections, assistant, competition and mobile navigation were exercised. Screenshots were visually inspected. Reports: `global-browser-final.json`, `global-python-final.xml`, `global-api-validation.json` and `global-integrity-validation.json` under `artifacts/reports/`.
- Nineteen live API probes returned HTTP200 after final API/worker rebuild. SQLite integrity is OK at migration `0005_competition`. Snapshot: **309,664 unique event IDs /310,205 source representations**, all **29,245 protected original IDs** present, four original forecasts byte-identical, all 19 protected model/experiment file hashes unchanged. Later legitimate syncs can change current counts.
- Historical raw checksums verified for all 162 completed partitions; 57 annual Parquet files retained. Global geometry hashes match manifests. Online SQLite recovery backup: `artifacts/backup-20261127T024610.db`; pre-upgrade backup remains separately preserved. These ignored local backups are not a remote disaster-recovery service.
- Post-validation host snapshot: 7,619 MiB RAM total, 2,944 MiB available, 3,173 MiB swap used, 118.56 GiB disk free. This is not peak resource telemetry. Per-container `docker stats` was unavailable due socket permissions; no protections or OS settings were changed. No new training was run; completed V2 artifacts were reused for frozen inference.

The 3D/global monitoring and research infrastructure milestone is complete and tested. All ten recommendations are recorded above with their remaining scientific acceptance work. Full GMPE/shaking, Slab2, waveform picking, author ETAS/NPP replication and new-region forecast validation are **incomplete**. No new model improvement or worldwide forecast skill has been established.

### Fault-label follow-up
Some source records have no individual fault name. The label resolver now reads source `fs_name`/`fz_name` group fields where available and qualifies those labels with the segment identifier. Records with neither retain a distinct identifier and explain the missing source attribute in the information panel. `source_name`, `name_status` and `name_source_field` distinguish supplied names from application labels. The Explorer searches both names and identifiers; generic missing-name labels do not repeat along map traces. No geometry/source file or model input was altered. Default-layer coverage: 4,700 named /1,335 group-only /3,275 with neither; the complete source also retains separately excluded folds/ridge context. Tests and final rendered outcome are recorded in PROGRESS.md.

Verified follow-up: 109 Python tests, four affected browser checks, lint/typecheck and production builds pass. Camera assertions and visual inspection also corrected a cross-viewport catalog-selection bug: selecting a distant trace now fits its actual catalog bounds. Named/group-only/missing source attributes, both themes and original geological controls are covered. Reports: `artifacts/reports/fault-name-validation.json` and `fault-name-browser-final.json`.

### Country coverage follow-up

The user's empty-country observation was confirmed: 71/177 acquired Natural Earth land geometries have no intersecting default GEM trace, and presence in the other 106 does not establish completeness. New country/source support disclosure, country deep links and visible default country traces distinguish true inventory gaps from missing files, filters and viewport truncation. The browser now requests up to 12,000 traces, sufficient for the current 9,310 default inventory.

A separate optional INGV EFSM20 layer adds 1,248 original modeled crustal-source top-edge projections under CC BY4.0. It has theme-aware dashed styling, actual source selection, opacity, metadata/parameter inspection and a distinct legend. Top edges may be buried: they never become mapped surface traces or enter proximity/bands/forecasts. Iceland's 8 modeled land intersections are kept separate from its 0 GEM trace count. Global source gaps remain; no unsupported geometry is drawn. New acquisition reuses checksum-valid raw files without a network request and preserves its original timestamp. Provider notice is in docs/licenses/EFSM20.md.

Full implementation/resume handoff: docs/FAULT_COVERAGE.md. Actual tests, source counts, rendered screenshots and preserved original scientific identities are in PROGRESS.md and artifacts/reports/fault-coverage-*. No model retraining or global forecast validation occurred.
