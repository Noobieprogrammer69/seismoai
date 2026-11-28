# SeismoAI

SeismoAI is a local earthquake intelligence and Earth exploration workspace. It combines worldwide catalog monitoring, a shared 3D globe / 2D map, attributed geological context and a Philippine experimental probabilistic forecasting laboratory.

**Research software:** forecasts are not exact earthquake predictions, certified early warnings, or official disaster advisories. Follow official authorities. Worldwide monitoring does not establish worldwide forecasting skill.

![Worldwide observational overview, captured from the actual local application on 28 November 2026](docs/screenshots/global-overview.png)

The screenshot is a historical local capture, not a live feed. Basemap: OpenFreeMap / OpenMapTiles / OpenStreetMap; [asset notices](apps/web/public/maps/LICENSES.md).

## Features

- One MapLibre renderer for globe, map, geology, underground context and bounded observation replay; linked event selection, search and local layer presets.
- USGS catalog acquisition, revisions, quality diagnostics, provenance manifests and country/location intelligence.
- Separately attributed GEM mapped faults, PB2002 tectonic boundaries and optional EFSM20 modeled top edges. Fault coverage is partial.
- Optional Street Explorer with provider-verified Panoramax/KartaView imagery; Mapillary needs your own public client token. Imagery coverage is not guaranteed.
- Archived whole-cell forecasts, probabilistic baselines, ML/deep-learning experiments, aftershock development benchmarks and append-only prospective evaluation.
- Nine reusable specialist agent roles, a local task ledger and optional Agent Office developer tooling, separate from the application.

## Technology and dependencies

Python **3.13**, FastAPI, SQLAlchemy/Alembic, SQLite, NumPy/Pandas/SciPy, scikit-learn and CPU PyTorch; Next.js, React, TypeScript, MapLibre, ECharts and Tailwind. SQLite is the tested local default; optional PostGIS is not fully validated.

Exact Python packages are pinned in [requirements.lock](requirements.lock) and [requirements-geology.lock](requirements-geology.lock); JavaScript packages in [apps/web/package-lock.json](apps/web/package-lock.json). [pyproject.toml](pyproject.toml) declares package groups. Node is pinned in [.node-version](.node-version) (26.7.0); native setup also needs npm and `uv`. Docker Compose is the tested alternative for the restricted local environment. Package installation and online source access require internet; no paid API is required.

## Install a fresh clone

```bash
git clone YOUR_REPOSITORY_URL SeismoAI
cd SeismoAI
cp .env.example .env
mkdir -p data/raw data/processed data/features artifacts/models artifacts/checkpoints artifacts/reports artifacts/forecasts .cache/street-services
```

Leave optional tokens blank. A source clone contains **no databases, raw catalogs, trained models, forecast archives or private Agent Office runtime state**. Empty/unavailable scientific states are expected until you explicitly acquire data or restore trusted local artifacts. Existing laptop installations should retain their original directories; do not bootstrap or retrain just to publish source.

For native development, install the pinned Node version, Python3.13 and `uv`, then run `make setup`. This installs dependencies and initializes/migrates SQLite; it does not train. Start API and web in separate terminals:

```bash
.venv/bin/python -m uvicorn seismoai.api:app --host 127.0.0.1 --port 8000
npm run dev --prefix apps/web -- --port 3100
```

For Docker, build **sequentially**, then start only the local API/web:

```bash
docker compose build api
docker compose build web
docker compose up -d --wait api web
# Web: http://localhost:3100 ; API/OpenAPI: http://localhost:8000/docs
# Stop only these project services:
docker compose stop web api
```

Docker API/worker use their container database default. When copying `.env.example` for Docker, comment out `DATABASE_URL`; the example's relative SQLite path is intended for native development. Compose reads `.env` automatically. Native Python loads it through python-dotenv; Next.js reads the root API's default loopback URL unless overridden in its environment. See [environment details](docs/LOCAL_SETUP.md).

The worker is optional and starts only explicitly: build `worker`, check `.venv/bin/python -m scripts.team resources`, then `docker compose --profile worker up -d --wait worker`. It synchronizes, issues/evaluates forecasts using existing artifacts and checks frozen competition windows; it **does not automatically train**. Leave it stopped during source publication and under memory pressure. `make dev` starts the worker too and is not the minimum startup path.

## Data and experiment reproduction

[docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) gives explicit, separate acquisition and training commands using the existing resumable scripts. Valid downloaded inputs and completed checkpoints should be reused. Acquisition can be large; training is optional and was not run for GitHub preparation. Do not use `make bootstrap` casually: it downloads, trains, backtests and issues a forecast.

Preserve local `data/` and `artifacts/` independently: GitHub source backup does not back them up. Provenance JSON stays in `data/manifests/`; its presence does not mean the referenced raw file is included. Historical model metrics require the original hash-matched private artifacts; current provider revisions need not reproduce them exactly.

## Verification

```bash
make test
make lint
# Supported full Python fallback when native async/socket tests stall:
make test-docker
# Only after frontend source changes; sequential with other heavy work:
make build
```

Publication-specific regressions require the Git CLI: run `.venv/bin/python -m pytest -q tests/test_github_publication.py` natively. The API runtime image has no Git; those four packaging-only tests explicitly skip there and must be verified separately.

Rendered tests use one software-Chromium worker against an initialized real local stack: `docker compose build e2e`, then `docker compose run --rm --no-deps e2e`. They require acquired data and trusted model archives; an empty source clone is not equivalent. The preceding integrated sprint passed **242 Python tests / 39 browser tests**, lint and production builds; those are recorded local results, not a GitHub CI claim. Publication-specific checks are in [docs/PUBLICATION_REVIEW.md](docs/PUBLICATION_REVIEW.md). GitHub Actions is manual-only; no deployment workflow is configured.

## Scientific scope

The evaluated reference uses Philippine **M4.5+, seven-day, 3° whole cells**. Unsupported settings remain unavailable. The corrected Random Forest reference was reproduced; newer candidates did not outperform it. No new forecast improvement is claimed. Historical test inspection is exploratory; prospective skill remains unestablished. Catalog completeness, revisions and publication-delay uncertainty matter. Mapped faults and photographs do not imply causation, hazard, shaking, damage or safety. Observation replay is not an as-of forecast.

See [MODEL_CARD.md](MODEL_CARD.md), [LIMITATIONS.md](LIMITATIONS.md), [EXPERIMENTS.md](EXPERIMENTS.md), [SCIENTIFIC_METHODOLOGY.md](SCIENTIFIC_METHODOLOGY.md) and [DATA_SOURCES.md](DATA_SOURCES.md). Never load joblib/pickle models from untrusted sources.

## Project handoff and licensing

Start with [RESUME.md](RESUME.md), [PROGRESS.md](PROGRESS.md) and the [task board](docs/agent-office/TASK_BOARD.md). [GITHUB_SETUP.md](GITHUB_SETUP.md) describes the reviewed source-only upload path. No push or deployment is authorized automatically.

[AGENTS.md](AGENTS.md), `configs/agent-office/agents/` and `docs/agent-office/roles/` preserve reusable agent instructions. Private `.codex`, `.agents`, `.aws`, `.local`, transcripts, tokens and machine settings are excluded. Office installation is optional; retain its upstream MIT notice.

No project-wide source license has been selected by the owner. Do not assume an open-source license: use a private repository for backup until that decision is made. Third-party software, map data, style, font and screenshot rights remain governed by their own notices; see [NOTICE.md](NOTICE.md). No third-party photographs or downloaded geological datasets are bundled in this source export.
