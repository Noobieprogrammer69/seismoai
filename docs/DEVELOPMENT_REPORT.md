# SeismoAI — development report

**Delivered:** an implemented and tested initial local research application, with real earthquake data, actual trained models and a working dashboard. The initial working-version acceptance criteria are met. The full advanced research program is not complete; incomplete work is listed explicitly below.

**Scientific scope:** probabilistic occurrence of cataloged M4.5+ earthquakes per 3° cell over seven days. No exact prediction, certified early warning, official advisory, shaking, damage, tsunami or agency endorsement claim.

## Completed functionality

- 15 Next.js dashboard routes: overview, map, forecasting, historical analysis, aftershocks, anomalies, faults, stations, research lab, model comparison, backtesting, data, system, settings and methodology. Pages use actual API data or explicit unavailable states.
- MapLibre observation markers, clustering, magnitude/depth styling, popups, region/time/magnitude/depth filters, station points, experimental forecast cells, full screen and a bundled public-domain Natural Earth context map. Optional street tiles are separate. The MapLibre 6 worker is served locally with its license.
- ECharts activity/historical plots, reliability diagrams, actual neural loss curves, model tables and actual Random Forest feature importance. Browser-persisted timezone/theme preferences; no persisted admin token.
- FastAPI query validation, pagination, nearby searches, documented endpoints, bounded administration, token authentication, rate limiting, CSV export, health/status and background-job state.
- Real USGS ingestion with count requests, adaptive partitions, retry/backoff, timeouts, pagination, checkpoints, deduplication, source revisions, incremental feeds/updatedafter and raw/processed separation.
- SQLAlchemy/SQLite WAL, Alembic migrations, indexes, source provenance, model registry, forecast archive and separate prospective evaluation results. Archive UPDATE/DELETE triggers were tested.
- Past-only cell features, separate future labels, purged chronological splits, calibration, learned ensemble weights, baseline fallback, three expanding-origin checks, blocked uncertainty and reporting-delay sensitivity.
- Actual supervised and neural training, checkpoints and reloadable local artifacts. Public anomaly requests score a saved checksummed reference; they do not fit a model.
- Explicit local scheduler, Docker resource limits, actual online SQLite backup, VS Code tasks/debugging and GitHub Actions configuration. Notifications remain disabled.

## Architecture

The root Python package `seismoai/` shares ingestion, schema, features, statistics, ML/DL, evaluation, forecasting, API and worker code. `apps/web/` contains Next.js/React/TypeScript/Tailwind, shadcn-style Radix components, MapLibre, ECharts and TanStack Query. SQLAlchemy uses SQLite by default; Parquet preserves analytical/training data and local files preserve model/checkpoint/report artifacts. The optional PostgreSQL/PostGIS profile is not fully validated. See [ARCHITECTURE.md](../ARCHITECTURE.md).

Docker publishes the web UI only on localhost:3100 and the API on localhost:8000. Port 3000 was already occupied by another application and was left untouched. No cloud deployment, purchase, subscription or external notification was made.

## Actual sources and dataset sizes

| Dataset | Actual acquisition |
|---|---|
| USGS catalog | **29,241 unique events**, M4+ acquisition floor, 3–23°N / 115–129°E buffered rectangle |
| Requested period | 1900 through acquisition on 2026-11-26 |
| Actual origin coverage | **1901-11-25 01:51:00 UTC through 2026-11-25 08:47:16.394 UTC** |
| Historical partitions | 19,040 (1900–2015); 3,326 (2015–2020); 3,930 (2020–2024); 2,945 (2024–acquisition) |
| Verification sample | 53 January-2025 events; deduplicated, not added again |
| Missing depth | Four early records retained, rather than discarding legitimate observations |
| Incremental proof | One actual synchronization fetched 59 updated records, applied 32 revised source payloads and inserted zero duplicate events; the scheduler then completed additional unattended syncs |
| EarthScope metadata | **69 station epochs**, including historical epochs; not necessarily 69 unique operating stations |
| Natural Earth | 20 actual generalized context polygons, **37,453 bytes**, public domain |
| Training samples | **13,632 cell-windows**, 568 issuance times, 24 cells, 15 features |

Raw responses/source versions, query URLs, timestamps, checksums and limitations are preserved. The exact initial training input was reconstructed from retained source records and its hash matched the original feature metadata. It contains 29,237 events because the four unknown-depth pre-2015 events were restored after feature generation; they do not affect training windows. Its snapshot is saved beside the models. New forecasts preserve their input catalog snapshots as well as data/model hashes.

USGS and EarthScope are the actual scientific acquisition providers. Natural Earth supplies cartographic context. PHIVOLCS remains an official reference link: no supported automated API or explicit extraction permission was established, and a certificate-verification failure was not bypassed. ISC, Global CMT, GEM, FDSN and HazardHunterPH were investigated; unacquired layers are not fabricated. Details and licenses are in [DATA_SOURCES.md](../DATA_SOURCES.md).

## Scientific limitations of the data

The requested century is not a complete or homogeneous catalog. A magnitude-4 acquisition floor, changing coverage, mixed magnitude scales and revised preferred solutions limit interpretation. MAXC diagnostics do not prove cell-wise completeness. Historical publication times are generally unavailable; first_seen records local receipt. A fixed reporting lag cannot recover historical knowledge exactly. These are catalog forecasting experiments, not a complete physical account of seismicity.

## Actual models and results

Version **20261126T140435-189f16**, random seed 42. Training: 2016-01-01–2022-07-01, 8,160 samples. Calibration: 2022-07-08–2023-08-04, 1,368 samples. Selection: 2023-08-11–2024-09-06, 1,368 samples. Final test: **2024-09-13–2026-11-13**, 2,736 cell-windows, **425 positive cell-windows**. Target windows are half-open and purged at segment boundaries.

| Model | Test Brier ↓ | Skill vs stationary Poisson | Log loss ↓ |
|---|---:|---:|---:|
| Historical frequency | 0.08665 | 2.83% | 0.27072 |
| Stationary Poisson | 0.08917 | 0.00% | 0.27676 |
| Smoothed Poisson | 0.09252 | -3.76% | 0.30723 |
| Recent-rate mixture | 0.08538 | 4.25% | 0.26742 |
| Logistic Regression | 0.08615 | 3.39% | 0.28793 |
| Random Forest | **0.08240** | **7.59%** | 0.26274 |
| Histogram gradient boosting | 0.08433 | 5.43% | 0.26724 |
| Poisson boosting | 0.08496 | 4.73% | 0.27063 |
| GRU | 0.08483 | 4.87% | 0.26981 |
| LSTM | 0.08542 | 4.20% | 0.27090 |
| TCN | 0.08452 | 5.22% | 0.26851 |
| Validation-selected ensemble | **0.08253** | **7.44%** | **0.26153** |

**Did ML demonstrate measurable improvement?** Yes, on this retrospective holdout against the implemented statistical references. Random Forest improved over stationary Poisson by 7.59% in Brier error. Its improvement versus the stronger recent-rate mixture was 0.00298 Brier units, with a descriptive blocked 95% interval [0.00054, 0.00571]. The selected ensemble's corresponding interval was [0.00156, 0.00429]. This does not establish prospective skill, generalizability or superiority over a full ETAS model, which is absent.

**Did deep learning demonstrate a reliable advantage?** No. GRU/LSTM/TCN had lower point-estimate Brier errors than stationary Poisson, but their blocked improvement intervals included zero. Their intervals against the recent-rate mixture also included zero. These negative/uncertain findings are retained.

Ensemble weights were learned on selection data. The ensemble remained selected even though Random Forest was slightly better on the final test; the test was not used to change the selection. Weight/selection reuse, calibration/early-stop reuse, multiple exploratory comparisons and finite blocks limit inference. No independent CSEP certification or prospective skill is claimed.

A frozen-model reporting-delay sensitivity run produced Brier 0.08279 (0 days), 0.08253 (1), 0.08307 (3) and 0.08331 (7). This cannot correct historical preferred-solution revisions. Detailed reliability values, precision/recall, false-alarm/missed-event metrics, count errors, conditional Poisson coverage and baseline comparisons are in `artifacts/reports/latest-training.json`. The selected ensemble's conditional Poisson count interval coverage was 98.28%; this is not classification accuracy or validation of its count distribution. PR metrics use average precision, as documented.

## Training durations and resources

Initial machine: i5-1335U, 12 CPU threads, 7.4 GiB RAM, no usable CUDA driver. The lightweight configuration uses two training threads.

| Trained model | Seconds | Completed epochs | Neural parameters |
|---|---:|---:|---:|
| Logistic Regression | 0.088 | — | — |
| Random Forest | 0.234 | — | — |
| Histogram boosting | 0.132 | — | — |
| Poisson boosting | 0.124 | — | — |
| GRU | 3.890 | 12 | 1,601 |
| LSTM | 1.086 | 12 | 2,129 |
| TCN | 1.059 | 11 | 1,537 |

The core training/evaluation run took **8.023 seconds**, including calibration/evaluation, and ended around **611.1 MiB RSS**. This is an ending measurement, not peak RAM. It excludes download/feature-generation time and later diagnostic work. A separate actual Isolation Forest reference fit took 0.107 s on 8,160 training samples. Timings are one observed run, not a hardware benchmark. All three neural artifacts/checkpoints are reloadable; automated resume-from-checkpoint remains incomplete.

## Executed validation

- **54 Python tests passed**, most recent complete run 7.55 s in Docker, including actual catalog/model integration, inference, forecast checksums, missing-depth handling, leakage, labels, calibration, serialization, database immutability, admin auth and prevention of public anomaly fitting.
- **Five browser tests passed**, 13.1 s, against the actual local stack: observation source/markers, filters, comparison, forecast unavailable states, research curves/archive, every research route, mobile layout and persistent preferences.
- **25 actual API checks returned HTTP 200**, including OpenAPI, exports, forecasts, analysis, models, stations and honest empty fault data.
- Production Next.js build, TypeScript, ESLint, Ruff and compatibility checks for 49 installed Python packages passed.
- Production npm audit: **zero reported advisories**. Full Python advisory auditing was not performed.
- An actual online SQLite backup passed `PRAGMA integrity_check` and contained 29,241 earthquake records.

Evidence: `artifacts/reports/validation.json`, `playwright-results.json`, `api-integration.json`, `npm-audit.json`, model reports and [desktop screenshot](../artifacts/reports/dashboard-desktop.png). Unit tests use synthetic fixtures only in a separate temporary database. Browser/real-data integration checks use the acquired catalog and actual trained artifacts. Native ASGI tests were blocked by sandbox socket/wakeup restrictions and interrupted; complete tests passed in Docker instead.

## Startup, training and troubleshooting

The current workspace already contains data and trained artifacts. Preview services were stopped after verification; files remain saved.

```bash
# From /home/jover/seismicAi, including a VS Code terminal:
docker compose --profile worker up -d --wait api web worker
# Dashboard: http://localhost:3100
# API docs: http://localhost:8000/docs
```

For a fresh copy:

```bash
make setup
make bootstrap
make data-history   # optional century catalog extension
make stations       # optional metadata
make dev            # native API + web + local scheduler
```

```bash
make features
make train          # statistical + ML + lightweight DL + validation ensemble
make backtest
make forecast
make test
make lint
```

`make train-ml`, `make train-dl` and `make train-baseline` are available, each creating its own run. Use `SEISMOAI_CONFIG=configs/research.json` for larger experiments; explicitly backfill that profile's bounds/threshold before generating features. See [README.md](../README.md) for isolated frozen-catalog replay, Docker tests, worker startup, rollback and backup commands. Do not retrain after every earthquake.

If a port is occupied, change SeismoAI's port instead of stopping unrelated applications. If host networking/async I/O is restricted, use Docker. Retry failed downloads with checkpoints intact; do not disable TLS. If artifacts are missing or fail checksums, restore a known local artifact or retrain. If admin buttons are disabled, configure a local token of at least 24 characters in `.env` and restart. Low-memory machines should use the lightweight profile. SQLite is the tested database; PostGIS requires additional setup and remains unverified.

## Incomplete work and next research steps

Incomplete: full spatial ETAS with secondary triggering/catalog simulation; licensed fault ingestion; XGBoost/LightGBM; Optuna/SHAP; autoencoder; actual waveform processing/picking and SeisBench; official pyCSEP tests; full PostGIS operation and optimized spatial queries; CUDA testing; automatic neural training resumption; cross-version calibration/promotion governance; external notification delivery; distributed authentication/rate limits; long-running operational validation; and independent prospective skill. A compact Transformer has architecture/checkpoint tests but no training result. Optional sources are not presented as acquired.

Highest-value next steps: preserve prospective catalog/revision availability, pre-register disjoint forecasts and evaluation criteria, establish completeness by cell/period and magnitude-scale assumptions, implement and test full ETAS, and compare on independent prospective windows. Additional neural architectures should follow those checks. Forecasts issued on 2026-11-26 have not expired yet; insufficient prospective evidence is the correct status.

See [SCIENTIFIC_METHODOLOGY.md](../SCIENTIFIC_METHODOLOGY.md), [EXPERIMENTS.md](../EXPERIMENTS.md), [MODEL_CARD.md](../MODEL_CARD.md), [LIMITATIONS.md](../LIMITATIONS.md), [ROADMAP.md](../ROADMAP.md) and [PROGRESS.md](../PROGRESS.md). No source commit was made because the workspace's managed `.git` mount is read-only and is not an initialized repository.

## Subsequent UI redesign

The application was redesigned in place on 26 November 2026, preserving the initial research artifacts and results above. See [the redesign report](design/REDESIGN_REPORT.md) for the map-first interface, actual geographic sources, additional read-only API filters, screenshots and final verification (58 Python tests / 6 browser tests). The running scheduler subsequently expanded the live database to 29,242 events; this does not change the frozen initial training experiment.
