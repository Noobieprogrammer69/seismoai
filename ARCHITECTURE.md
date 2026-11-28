# Architecture

```mermaid
flowchart LR
  USGS[USGS catalog and feeds] --> Ingest[HTTPX acquisition / checkpoints]
  ES[EarthScope station service] --> Station[Optional station adapter]
  Ingest --> Raw[Raw GeoJSON / SHA-256 manifests]
  Ingest --> DB[(SQLAlchemy / SQLite WAL)]
  DB --> Parquet[Versioned analytical Parquet]
  Parquet --> Features[Past-only cell feature snapshots]
  Features --> Training[Statistical / sklearn / PyTorch training]
  Training --> Evaluate[Calibration / selection / chronological test]
  Evaluate --> Artifacts[Local model registry and artifacts]
  Artifacts --> Forecast[Experimental forecasting engine]
  Forecast --> Archive[(Immutable forecast archive)]
  DB --> API[FastAPI REST API]
  Archive --> API
  API --> Web[Next.js / MapLibre / ECharts]
  Worker[Explicit local scheduler] --> Ingest
  Research[Separately reviewed manual research] --> Training
  Worker --> Forecast
```

The root `seismoai/` package owns actual implementations. `apps/web/` is the frontend. `services/` and `research/` document future package boundaries without duplicating logic. Container volumes preserve `data/` and `artifacts/`.

Database tables: earthquakes, source_records (append-only observed revisions), ingestion_jobs, model_versions, forecasts, prospective_results. SQLite uses WAL, a spatial/time composite index and time/magnitude indexes. Nearby queries use a bounding rectangle followed by a spherical distance calculation. PostGIS schema migration adds generated geometry/geography and GiST indexes; PostgreSQL execution and optimized spatial API paths remain to be validated.

The browser uses same-origin `/api` rewrites; it does not receive a database URL or admin secret automatically. Admin actions require a constant-time checked bearer token and are serialized by both a worker limit and cross-process file lock. The API defaults to one process. In-memory request limits are appropriate for local operation; distributed rate limiting/authentication is future work.

Forecasts are protected by SQLite UPDATE/DELETE rejection triggers. Issuance snapshots include the catalog hash, model version, cutoff, cells, threshold, validity and payload checksum. Expired forecasts are evaluated in a separate results table; archive rows are never overwritten. Model paths are relative to the repository root and portable into `/app` containers.

No Redis, cloud accounts, external AI service or paid API is required. Notifications are disabled. Optional scientific sources can be unavailable without breaking monitoring.

MapLibre’s separately packaged worker is copied with its BSD license by prebuild/predev and served from the same origin. Detailed global OpenFreeMap/OpenMapTiles vector tiles provide the geographic basemap using locally versioned dark/light styles, with original data attribution and style licensing. An online connection is required for tiles/glyphs/sprites; failures show an actionable state while the catalog list remains usable. Natural Earth place/country reference files support local search and camera extents. Anomaly fitting is offline; the public endpoint only loads a checksummed reference artifact and scores recent features. New forecast catalog snapshots are preserved beside their immutable payloads.

The frontend separates the application shell (`dashboard.tsx`), map/list/forecast coordination (`monitoring-workspace.tsx`), MapLibre lifecycle/layers (`earthquake-map.tsx`), and saved-model/historical/data tools (`research-workspaces.tsx`). Event queries are limited to 1,500 recent matching records, optionally constrained to the visible map extent. Client exports identify the loaded filtered subset. Forecast polygons use archive bounds without spatial interpolation; regional probabilities are not summed.

Read-only API additions: `/api/experiments/{version}`, `/api/data/datasets`, historical `/api/analysis` date/bounds filters with bounded caching, and actual storage totals in `/api/system/status`. Database schema, ingestion and model training behavior are preserved.

The toolbar clock owns its timer in a separate component, so one-second clock updates do not recreate scientific charts or map data sources. Browser checks verify that the research chart canvas survives a clock tick.

## V2 additions
`etas.py` implements a restricted regional marked branching process with finite-domain conditional likelihood, normalized truncated Omori triggering, Gaussian spatial offspring, fixed empirical cell background and recursive catalog simulation. `point_process.py` is an original small recurrent exponential marked point-process baseline. `research_v2.py` records frozen exploratory comparisons separately from the active registry; completed reports are checksummed and readable at `/api/research/v2`. Negative experiments cannot overwrite the active pointer.

`location.py` uses indexed coordinate bounds followed by great-circle filtering, returning bounded observations and aggregate history. Radius occurrence forecasts remain unavailable without a validated joint model. UI additions: `/location`, `/replay`, `/upgrade`, `/journal`, `/performance`. Existing map provider/coordinates and trained model paths are preserved.

`forecast_verifications` adds catalog-hash-versioned immutable verification records (migration 0004). New issues begin five minutes after computation starts, must be archived before validity begins, and carry separate issued/valid-from/cutoff times. Journal performance excludes legacy timing and overlapping windows within identical configurations.

`durable.py` commits via fsync and same-directory atomic replacement. Feature generations are immutable files selected by atomic metadata. Main training stages persist checksums and neural RNG/optimizer/scheduler/best states; one prior epoch is retained. `resources.py` provides RAM/RSS/disk gates and shared CLI/admin/scheduler serialization. Startup records abandoned jobs as interrupted; expensive training is resumed explicitly. Partial legacy ETAS/NPP runs do not have full resume support.

## Final recovery additions
- Forecast JSON exports now use atomic create without overwrite; startup can restore interrupted exports from a verified immutable database record, preserving damaged copies for inspection. Forecast catalog snapshots are verified and committed atomically too.
- Dead database ingestion jobs are marked interrupted only while the shared worker lock is free. Scheduler heartbeat writes are bounded to 30 seconds; overdue heartbeats are shown honestly as stopped-or-busy rather than live.
- Equal-update USGS feed payloads cannot erase richer catalog uncertainties; all source representations are retained. Cached local partition replay retains acquisition timestamps separately from processing time.
- Existing EarthquakeNPP files are checked against their stored checksum and reused without a new download or rewritten acquisition time. Resource limits are forwarded to API/worker through Compose.


## Observational intelligence and geological reference layers

`intelligence.py` generates bounded-period regional briefings with an explicitly preceding 364-day descriptive comparison. `geology.py` verifies frozen reference geometry, computes mapped lengths and minimum WGS84 geodesic distances, provides bounded nearby-event/place context and approximate local-projection buffers. Raw geology is independent of the event database; source manifests retain licenses/hashes. Read-only `/api/intelligence/overview`, `/api/faults`, `/api/faults/proximity`, `/api/faults/{id}`, `/api/faults/{id}/distance`, `/api/faults/{id}/band`, `/api/tectonics`, `/api/earthquakes/{id}/geography` and license routes support the new workspaces.

Overview uses its own briefing component and compact instance of the preserved map. Explorer retains bounded catalog queries and its linked inspector; selected faults occupy that inspector. The dedicated fault workspace supports catalog/proximity controls and map-focused details. MapLibre sources are separate for faults, plate boundaries, observations, analysis geometry and archived forecasts. Theme changes restyle rather than recreate camera/selection. Geological reference data are **not inputs to the current trained models**. Forecast explanations use structured templates over immutable actual outputs.

## Global extension
Native MapLibre globe/Mercator, global fault inventory and lazy global analysis workspaces extend the existing UI; no map engine rewrite. New modules: `global_catalog.py` (budgeted/resumable ingestion and annual Parquet), `global_geology.py` (full-resolution measurements, STRtree display queries and conservative ECEF pruning), `geography.py` (countries/quality/geodesic depth sections), `competition.py` (frozen inference/protocol/verification), `competition_recovery.py` (DB-canonical export recovery), `assistant.py` (bounded deterministic evidence routing). Original `features.catalog` and regional export defensively exclude unrelated global data. Schema 0005 adds append-only competition entities without rewriting original forecasts. Scheduler global feed sync is serial with regional jobs; hourly competition checks do not refit models. JSON protocol/window exports and input snapshots are local/ignored, with immutable canonical database records. See docs/GLOBAL_UPGRADE.md for actual scope and unresolved scientific tracks.

## Geological coverage support

`seismoai/fault_coverage.py` caches original-geometry GEM/country intersections via STRtree and returns source presence, contributor counts, explicit unavailable-vs-zero and completeness-not-established states. `/api/global/faults/coverage` powers lazy country disclosure; Country Intelligence includes this support assessment. Existing GEM and dedicated Philippine adapters/geometry remain unchanged. Map queries stay bounded at 12k and disclose truncation/filters.

`seismoai/efsm20.py` separately validates a checksum-pinned optional EFSM20 processed layer. `/api/geology/efsm20/status` exposes availability, `/api/geology/efsm20` provides bounded/dateline-aware viewport model geometry. The 1,248-source collection is only fetched for a visible layer. It uses its own source/layers/legend/inspector, persists through map-style rehydration, and never enters GEM distance/band queries or training. No database schema or scientific-model change. Missing/corrupt optional data reports unavailable.

## Unified Earth workspace milestone — 28 November 2026

`MonitoringWorkspace` coordinates Surface, Geology, Underground, Forecast and Historical modes around the existing mounted `EarthquakeMap`. Mode changes apply validated layer settings without replacing the renderer, map provider, selected event or camera. Timeline timer state is isolated in `EarthTimeline`; unchanged daily chart options are memoized. `EarthSection` uses the existing bounded geodesic corridor API, actual depths and linked event selection. Historical event-age colors reference the replay cutoff. A selected linked event outside the loaded filter is explicitly identified.

Layer presets are validated local browser preferences, capped at ten custom sets. The command palette navigates implemented routes. Specialist routes remain available under collapsed workspace groups. No second WebGL engine or new paid dependency was introduced.

`event_products.py` adds on-demand metadata-only ComCat acquisition for locally known IDs. A cross-process lock serializes requests; 20 attempts/hour, 3 MiB/response, 100 MiB local cache cap, fixed official endpoint and no redirects bound network/disk use. Atomic content-addressed raw responses and provenance receipts precede a latest-snapshot pointer. Existing source records provide the bounded origin revision timeline. Product files/HTML are linked, never automatically ingested or executed, and never become forecast inputs.

`aftershock_benchmark.py` executes a separate checkpointed frozen-model development evaluation under the shared research lock, with two numerical threads. `research_reports.py` verifies saved report paths/checksums; its public endpoint cannot launch training. Original inference modules, model artifacts, issued forecasts and competition code remain protected. Detailed protocol/results are in EXPERIMENTS.md.

## Earth-to-street context

Street Explorer is a lazy child of the existing MapLibre component. The same map becomes an overhead minimap; no duplicate globe/map renderer. Optional MapillaryJS owns one active imagery viewer, or a single on-demand/disposed Three renderer displays a source-declared Panoramax360 photo; static perspectives need no new WebGL context. Capture metadata/location, original search coordinate, source credit and geographic analysis remain distinct.

The imagery provider contract isolates Mapillary browser-client Graph/vector access, keyless KartaView and Panoramax STAC. Fixed backend metadata destinations, validated public processed assets, cross-process request locking, persisted budgets, atomic bounded caches, cancellation and coarse per-coordinate scientific caches keep costs/resources bounded. Explicit Nominatim search is not autocomplete. Scientific profile/assistant/section endpoints reuse existing indexed catalog and WGS84 geological routines. Hazard and unsupported street/radius forecasts do not receive made-up fallbacks. See docs/STREET_EXPLORER.md and FREE_SERVICES.md.

Street's local profile replaces the broader workspace observation/density display while its filters remain saved, preventing mixed earthquake scopes. Radius, calculated fault connection/nearest point and recorded epicenters use distinct feature roles/styles. Native attribution remains expandable; the phone drawer starts below map entry controls, and only the scientific content scrolls. Final145backend/31browser checks verify these behaviors.

## Private developer control center

Agent Office is an isolated pinned npm package in tools/agent-office, with official transcript ingestion and MCP. It is outside the SeismoAI API/database/frontend dependency graph. Native operation binds localhost; the restricted-session alternative is a readonly, credential-free Docker observer of actual Codex session files. SQLite task ownership/history is separately stored in ignored .local/agent-office, using immediate transactions and independent review gates. It is coordination, not a security boundary or automatic scientific model promotion service. Existing application schemas, trained models and issued forecasts are unchanged. See docs/agent-office/TEAM.md.

## Atlas product sprint — 28 November 2026

The ordinary scheduler no longer registers a training period. Its durable heartbeat explicitly records `automatic_training.enabled=false`; serial sync, frozen inference/competition and evaluation remain scheduled. Manual administrative training still needs a separate reviewed research task; the training implementation and frozen competition code identities are unchanged.

Saved-location diagnostics capture one UTC observation clock and filter future origins in SQL before the candidate cap. This does not reconstruct historical publication availability. Explorer archive recovery checks the issued region, evaluated configuration, dates and complete original cell geometry before restoring controls/camera in the same mounted renderer. The interface labels the fixed archived UTC validity interval. Native map attribution and catalog context occupy separate rows, with Street's existing layout preserved. Verification and open audit findings: `docs/agent-office/SPRINT_20261128.md`.

Overview now exposes the actual applied `minimum_magnitude` beside its existing bounds and map limit. Display labels must use that response metadata; it is an observation filter, never a completeness estimate. The Region control uses a stable server/client readiness snapshot and stays disabled before client listeners are usable, preventing an SSR selection from being lost during initialization. This introduces no clock-driven renderer or chart recreation. Independent final rendered acceptance is recorded in the sprint report.

Runtime handoff: the new scheduler image is built and independently tested; it is currently paused below the RAM-start gate (OPS-004). The existing stopped scheduler snapshot predates activation and is not evidence of a running updated heartbeat. API/web are healthy; normal background synchronization is not claimed resumed.
