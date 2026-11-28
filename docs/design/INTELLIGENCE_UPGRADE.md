# Navigation and geological intelligence upgrade — 26 November 2026

The upgrade extends the existing application in place. OpenFreeMap/MapLibre geography, local fonts, readable themes/density, catalog ingestion, trained models and immutable forecast journal are preserved. No real model was retrained and no forecast was rewritten.

## Distinct workspaces

Overview answers what is happening now: server-calculated M4+ activity in selected research bounds and a 1/7/30-day period, strongest and latest M5+ observations, a compact real map, descriptive preceding-year rate comparison, candidate aftershock analysis, saved-location observations, active forecast/model context and actual synchronization status. Comparisons are not significance tests or precursor warnings. Links lead to detailed workspaces. Explorer retains date/depth/magnitude/extent filters, bounded observation loading and linked event inspection, export, density/station layers, search, measurement, actual playback links and archived forecast controls.

Navigation groups Monitor, Forecast, Geography, Analysis, Research, Learn and System. `/learn` and `/glossary` explain scientific concepts; contextual buttons reveal concise definitions in place. Simple/Advanced preferences persist; advanced mode discloses source fault attributes and event quality. Both modes use identical observations/models and retain uncertainty.

## Genuine reference geology

`make geology` runs `scripts/acquire_geology.py` and validates/reuses existing raw files. GEM raw GeoJSON is pinned to commit `56816508ad92fd6846dad1163b1c8c01376a2cd1` (12,302,802 bytes / 16,195 features). The delivered layer selects **116 dedicated Philippines constituent segments**, licensed CC BY-SA 4.0. A preliminary 221-feature geographic subset mixed Philippines, Taiwan, EOS and Bird interpretations; rendered selection exposed overlapping traces. Corrected source selection preserves raw data and excludes those overlaps and plate-boundary records. Names and scientific attributes come from GEM, not hand-drawn lines. PHIVOLCS detailed redistribution permission was not established; official resources remain linked.

PB2002 uses 241 genuine global boundary features from the Nordpil/Ahlenius conversion pinned to `339b0c56563c118307b1f4542703047f5f698fae`, Bird (2003), ODC-By 1.0. Short thick cyan dashes indicate original `Type=subduction`; other/unspecified boundaries use long thin dashes. No slab-depth, trench precision, volcano or focal-mechanism geometry is invented.

Faults have contrast outlines, zoom-scaled widths, source-based movement colors, names at useful zooms, hover and selected highlighting, independent opacity, source metadata and legends. A selected fault opens verified details, mapped length, nearby reference settlements and bounded recent catalog context. Unsupported recurrence, fault-system, accuracy, slip or rupture fields remain unavailable. Advanced attribute tuples retain source uncertainty bounds.

## Distances and interpretation

Location search, coordinates, saved places and map picking support WGS84 point-to-trace proximity and ranked nearest segments. Numeric minimization along each piecewise geodesic includes endpoints and conservative lower-bound pruning. Its 0.01 m optimization tolerance is numerical, not map accuracy. The shortest connection line and nearest selected segment are visualized. Up to three segments can be compared using actual mapped length and compiled movement.

Optional 0.1–50 km bands use round polygon buffers of 2 km-sampled geodesics in a local ellipsoidal azimuthal-equidistant plane. They are approximate geographic tools, **not official hazard boundaries or safety zones**. Projection/polygon error and unknown trace accuracy remain. Distance from a surface trace is not distance to a fault at depth or a shaking estimate; earthquakes are never automatically attributed to the nearest trace.

## Forecast explanations

Expandable explanations use actual selected archived cell probabilities, bounds, magnitude, horizon, dates, baseline and model version. Baseline differences are not misrepresented as changes across forecast issuances. No causal explanation is invented. Existing retrospective/test-reuse/reporting-delay limitations and insufficient prospective evidence remain visible. No unsupported regional probability is obtained by summing cells.

## Verification and runtime

Validation results and screenshots are recorded in PROGRESS.md and `artifacts/reports/navigation-geology-validation.json`. The first rendered pass caught the overlapping-source issue; subsequent verification uses the corrected Philippines constituent. Heavy builds/tests run sequentially with one software-rendered browser worker. This host blocks native async tests; the direct Docker test command is the verified route here.

Start the existing services:

```bash
docker compose --profile worker up -d --wait api web worker
# http://localhost:3100 ; http://localhost:8000/docs
```

After source changes, build sequentially:

```bash
docker compose build api
docker compose build web
docker compose build worker
docker compose --profile worker up -d --wait api web worker
make lint
docker compose run --rm --no-deps --volume "$PWD:/workspace" --workdir /workspace api python -m pytest -q
docker compose build e2e
docker compose run --rm --no-deps e2e
make checkpoint
```

Native VS Code terminals outside this restricted host can use `make dev`, `make test` and `make geology`. For initial acquisition in Docker, run the acquisition script from a mounted workspace as with the test command. Valid local downloads and original acquisition dates are reused. Missing/corrupt reference layers show unavailable states; use `make geology` to recover and restart API to reload static reference data.

Remaining work: permission-backed detailed PHIVOLCS refreshes; authoritative province/municipality polygons; quantitative mapping uncertainty; independent prospective skill; local slab/volcanic/focal-mechanism/GNSS/waveform/ground-motion capabilities. No equivalent placeholder layers or fabricated research results were introduced.


Final verification: **83 Python tests passed in 12.61 s**; **15 full Playwright checks passed in 98.94 s**, followed by **four targeted checks in 38.1 s** after mobile selector/coordinate spacing refinement. Ruff, ESLint, TypeScript, production API/web builds and dependency compatibility checks pass. Twelve actual API checks returned HTTP 200. Screenshots were visually inspected at desktop and mobile widths in both themes. SQLite integrity is OK; 29,242 events, 29,295 source records and four forecasts preserved. Active model checksum matches. Source-only checkpoint uses the separate local recovery Git metadata; no datasets, trained binaries or secrets are included.

A final mobile screenshot review also separated zoom controls from the map tool strip. An explicit no-overlap browser assertion passed in an additional 7.6-second targeted check. The complete 15-test report and four-test refinement report remain preserved separately from the latest targeted result.
