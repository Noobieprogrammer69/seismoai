# SeismoAI interface audit — 26 November 2026

The existing application uses Next.js 16/React 19, MapLibre 6, ECharts and TanStack Query. Fifteen route views share a monolithic dashboard component. FastAPI/SQLAlchemy serve the SQLite catalog, model reports and append-only forecast archive. USGS ingestion, chronological sklearn/PyTorch training, saved artifacts and scientific evaluation are working and must be preserved.

## Problems found

- The overview devotes its first screen to a slogan, four large summary cards and repeated research badges. The map receives a small fraction of the workspace.
- Navigation is wide, headings oversized, and decorative card variations compete with scientific measurements.
- The real Natural Earth 1:110m context polygons are too generalized for island/city inspection. The optional OSM raster overlay is hidden by default.
- Map selection is disconnected from the event list. No geographic search, scale, coordinate readout, saved views or structured layer manager exists.
- Forecast cells are genuine, but their settings, map and metadata require substantial scrolling.
- Research models use repetitive cards. Historical controls cannot select dates. Provider information is scattered across cards. Chart colors are hardcoded for dark mode.

## Implementation direction

A compact navigation rail and toolbar surround a full-height map workspace. A linked, resizable event/forecast inspector and collapsible analysis strip provide detail without obscuring the geography. Scientific pages use compact tables, aligned metadata and focused charts. Inter and IBM Plex Mono are bundled locally. Theme and workspace preferences persist locally; credentials remain session-only.

## Verified external geography

- OpenFreeMap dark and positron MapLibre styles, TileJSON, and global vector source were retrieved successfully on 2026-11-26. Official documentation permits free commercial use without keys or request/view limits; no SLA is promised. Attribution includes OpenFreeMap, OpenMapTiles and OpenStreetMap. Online viewport requests only; no bulk/offline tile download. https://openfreemap.org/quick_start/ https://openfreemap.org/tos/
- Natural Earth 1:10m populated-place gazetteer: 7,342 actual place coordinates, plus 177 country extents (1:110m), public domain, acquired programmatically. This enables local geographic search without a third-party geocoder. It is a reference gazetteer, not an address database. https://www.naturalearthdata.com/about/terms-of-use/
- Fault geometry remains unavailable. GEM's open global active-fault database is CC BY-SA 4.0, but regional coverage/licensing suitability has not been established in this application. No approximate fault or plate lines will be drawn. https://github.com/GEMScienceTools/gem-global-active-faults

## Design references

The design adapts map/list coordination from USGS, separate layer/time controls from Windy's official map tutorial, extent and orientation controls from ArcGIS, geographic focus from Google Earth and Copernicus Browser, focused metric displays from Grafana's dashboard guidance, and compact navigation/shortcuts from Linear. It does not copy their visual layouts.

References: https://earthquake.usgs.gov/earthquakes/map/ ; https://www.youtube.com/watch?v=75ysdcgyTr8 ; https://doc.esri.com/en/arcgis-online/latest/get-started/view-maps-mv.html ; https://earth.google.com/ ; https://browser.dataspace.copernicus.eu/ ; https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/ ; https://linear.app/changelog/2026-03-12-ui-refresh

## Acceptance checks

Verify actual vector tile rendering, geographic coordinates, linked selection, regional/global navigation, filters, layer toggles/opacity, forecast missing states, persisted preferences, exports, keyboard navigation, every route, and desktop/laptop/mobile layouts. Preserve and run the scientific/API tests. Record screenshots and results in PROGRESS.md.

## Refinements found during rendered review

- Increased true basemap land/water contrast and preferred original English/Latin name fields to avoid unsupported glyph boxes; geographic sources remain unchanged. Adapted styles and complete license notices are served locally.
- Moved chart legends above plotting areas after screenshot review found them overlapping axis labels.
- Fixed timestamp handling for explicit UTC offsets in downloaded dataset manifests. Added browser assertions for populated inventory rows and page errors, beyond initial heading checks.
- Shared the query provider across routes and corrected toolbar refresh to invalidate the visible catalog query.
- Added keyboard resizing and independent opacity controls for observations, density, stations, boundaries and probability cells.
