# SeismoAI redesign delivery — 26 November 2026

The existing application has been redesigned in place. Its FastAPI/SQLAlchemy database, acquisition worker, statistical models, sklearn/PyTorch artifacts, training commands, administrative authentication and immutable forecast archives remain intact. No models were retrained for this UI task.

## Delivered interface

- A full-height monitoring/forecasting map workspace, compact collapsible navigation, region/search/sync/time/theme toolbar, linked event inspector, keyboard/pointer resizing, collapsible activity timeline and responsive mobile drawer.
- Locally bundled Inter / IBM Plex Mono, restrained neutral dark/light surfaces, compact tables, clear focus states and functional scientific accents. Marketing headings, repetitive summary cards and decorative badges removed from monitoring.
- Genuine detailed global vector geography from OpenFreeMap / OpenMapTiles / OpenStreetMap, centered/fitted to Philippine research bounds initially. Local styles adjust contrast and English/Latin label preference; original geometry and tile sources are unchanged. Attribution and full style license notices remain visible.
- Natural Earth local search: 7,342 place coordinates and 177 country extents. Search prioritizes place-name matches, supports numeric latitude/longitude and sends no search text to an external geocoder.
- Real event clustering, magnitude sizing, selectable depth/magnitude/age/source colors, synchronized list/map selection, original source links and reported uncertainty units. Real station epochs, observation density, boundaries and archived probability cells have layer visibility/opacity controls and source metadata.
- Geographic zoom/pan/orientation, global and region fit, fullscreen, metric scale, cursor coordinates, saved view, date/depth/magnitude filters, optional viewport query bounds and CSV/GeoJSON exports. Exports explicitly cover at most 1,500 loaded filtered observations.
- Actual probability cells with forecast configuration, issuance/expiry/cutoff/version, expected counts, available uncertainty, baseline Brier comparison and visible research limitations. Unsupported configurations remain unavailable. No interpolation or addition of cell probabilities creates an unsupported regional probability.
- Research family/run/experiment/evaluation tabs with real saved metrics, loss curves, partitions, model architecture descriptions and recorded configuration. Individual saved experiments can be inspected. Training controls retain token authentication and real job states.
- Historical UTC date/region filters, frequency, magnitude-frequency, depth, inter-event and latitude-band charts, completeness diagnostics and annual tables. Data management uses bounded inventories and actual quality/synchronization records. System status includes actual artifact/data storage totals.

## Backend scope

Read-only additions are `/api/experiments/{version}`, `/api/data/datasets`, date/extent filters on `/api/analysis`, inter-event/regional aggregate fields, and storage totals on `/api/system/status`. Historical calculations remain server-side. Invalid geographic/date bounds return validation errors. Dataset inventory excludes checkpoints and malformed non-object JSON. No database schema or scientific training behavior changed.

## Sources and availability

Mapping endpoints, provider terms, attribution and style licenses were verified against official OpenFreeMap documentation and the actual downloaded styles/TileJSON. Natural Earth raw files and source checksums are retained. See DATA_SOURCES.md, data/manifests/ui-*.json and apps/web/public/maps/LICENSES.md.

The detailed map needs an online connection for tiles, glyphs and sprites; the provider has no SLA. Faults, tectonic plate geometry, terrain, satellite and spatial aftershock surfaces remain explicitly unavailable. No approximate geological overlays were introduced. Global geography is available; earthquake observations and forecast training remain regional.

## Verification actually performed

- 58 Python tests passed in Docker, 7.86 seconds, including original scientific pipeline/model reload/leakage/archive/auth tests and added filter/inventory tests.
- Six Playwright/Chromium tests passed, 35.3 seconds, against the actual production stack and acquired catalog. Coverage includes real vector-source completion, marker coordinates checked against the database response, map/list selection, geographic search, layers/styles, exports, keyboard resizing, forecast unavailable states, research tabs, populated source tables, all routes, mobile navigation and persisted theme/timezone, actual CSV/GeoJSON downloads and stable chart canvases across clock ticks.
- Screenshots inspected at 1440×1100, 1280×800 and 390×844. Rendered review caught and corrected axis/legend overlap, missing glyph boxes, a UTC-offset timestamp crash and excessive data-table height.
- Ruff, ESLint and TypeScript passed. Native and Docker production builds succeeded. Production npm audit reported zero advisories. No additional Python advisory audit was performed for this redesign.
- The existing worker completed actual incremental synchronization during testing: final observed catalog 29,242 events / 29,295 source records. Active model version remains `20261126T140435-189f16`; model metrics were not recomputed or changed. Quality-report timestamps can lag the live database; the UI displays the report's processing time.

Results: artifacts/reports/ui-validation.json and playwright-results.json. Screenshots: redesign-desktop.png, redesign-inspector.png, redesign-laptop.png, redesign-mobile.png, redesign-forecast.png, redesign-research.png, redesign-historical.png and redesign-light.png in artifacts/reports/.

## Run and troubleshoot

```bash
docker compose up -d --wait api web
# http://localhost:3100
# Existing scheduler can be started separately if needed:
docker compose --profile worker up -d worker
```

For future source changes, build with `docker compose build api web worker`. Native VS Code terminals can use `make dev` where local port binding is allowed. This managed host blocks native local sockets, so Docker provided the runtime/browser verification.

Use the map Retry control for failed geographic resources and inspect `docker compose logs --tail=60 api web` for API failures. The observation list remains available during basemap failures. Administrative operations require a configured server token of at least 24 characters; tokens are never persisted in browser storage. Forecast configurations beyond the archived M4.5+, seven-day, 3° ensemble require a separately evaluated experiment and archive, not UI extrapolation.

Existing scientific limitations, including unestablished prospective skill and incomplete full ETAS/fault/waveform research, remain in LIMITATIONS.md and MODEL_CARD.md. This redesign makes no new forecasting-skill claim.

## Subsequent navigation/geology delivery

The original unavailable-fault/plate status in this historical report is superseded by [INTELLIGENCE_UPGRADE.md](INTELLIGENCE_UPGRADE.md). Overview now has a distinct calculated briefing; Explorer preserves the full investigation workspace. Actual licensed reference faults and tectonic boundaries, contextual education and geodesic tools were added without changing trained model artifacts.

## Atlas rendered verification — 28 November 2026

In-place corrections preserve the existing map engine, provider, licensed assets and clock isolation. Main map attribution now has its own space above catalog context; phone scale/controls/coordinates remain separate with credits expanded. Archived forecast recovery restores the actual Philippine24whole-cell configuration/camera in the same renderer, labels fixed year/UTC validity and keeps unsupported configurations unavailable. Region input stays disabled until client listeners are ready; a controlled held-real-script regression independently reproduces and fixes lost prehydration selection.

Overview scope, magnitude and map-limit labels follow explicit actual response metadata, with neutral missing states. Loaded real-source captures `intelligence-overview-global.png` and `intelligence-overview-regional.png` show WorldwideM4.5+ and selected-extentM4.0+ respectively; final desktop/tablet/phone dark/light attribution and both archive-entry PNGs are in artifacts/reports. Atlas and Sentinel visually inspected the final changed views. No new page, provider, geological approximation, street/building forecast or model fit.

Final production build passed (31routes/two workers); full source-mounted Python242passed, Ruff/ESLint/TypeScript passed, full cold software-Chromium39passed with zero skips/retries/failures. Earlier rendered failures and corrected checks are preserved; native host timeout124 remains separate. Complete evidence/runtime resource hold: [Atlas sprint](../agent-office/SPRINT_20261128.md) and artifacts/reports/sprint-validation.json. API/web are healthy; worker restoration awaits an actual passing RAM gate under OPS-004.
