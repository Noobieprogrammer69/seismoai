# Publication and third-party notices

The project owner has not selected a project-wide software license. This preparation does not grant a new license or apply a third-party license to original SeismoAI code. A private GitHub repository is the recommended source-backup destination until the owner decides on a source license. Git visibility and licensing are separate decisions.

Retain the following independently applicable notices:

- MapLibre/OpenFreeMap styles, OpenMapTiles/CARTO design and NASA GIBS references: [map notices](apps/web/public/maps/LICENSES.md). Online OSM-derived maps require attribution and retain their ODbL terms. No bulk tiles are bundled.
- Natural Earth bundled generalized boundaries and place coordinates: public domain, source/provenance in [DATA_SOURCES.md](DATA_SOURCES.md) and `data/manifests/`.
- Inter and IBM Plex Mono: SIL OFL1.1; [full notices](docs/design/FONT_LICENSES.md). Fonts and MapLibre worker are restored from pinned npm dependencies, not copied node_modules.
- GEM reference data: CC BY-SA4.0; PB2002: ODC-By; optional INGV EFSM20: CC BY4.0, [notice](docs/licenses/EFSM20.md). The raw/processed scientific geometry is excluded; retain attribution when reacquiring or displaying it. Derived screenshots containing such layers retain their source terms.
- The included screenshot `docs/screenshots/global-overview.png` is an unchanged actual local rendered capture from28November2026, copied from `artifacts/reports/intelligence-overview-global.png`. It shows public catalog information and online basemap context, no Street photographs or saved personal locations. Preserve its visible OpenFreeMap/OpenMapTiles/OpenStreetMap attribution and the map notice link; this is not agency endorsement.
- Agent Office0.3.0: the pinned dependency is not vendored; reusable copied upstream skill text retains [upstream MIT license](docs/agent-office/LICENSE.md). The experimental observer fork under `tools/agent-office-observer-fork/` is excluded and remains local, pending its separate review.
- USGS and contributing networks can have different rights; photographs/products retain provider-specific terms. See [DATA_SOURCES.md](DATA_SOURCES.md) and [FREE_SERVICES.md](FREE_SERVICES.md). Metadata links do not authorize arbitrary product or imagery redistribution.

Pinned dependency manifests remain included. No claim of a comprehensive dependency vulnerability or legal clearance audit is made. No credentials, proprietary dataset binaries, third-party street photographs or private Office sessions are intended for publication.
