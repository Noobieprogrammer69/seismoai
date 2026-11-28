# Free geographic services

Verified during implementation on2026-11-28. Default local operation has no billable API dependency. Public availability and provider terms can change; no service-level or worldwide photographic coverage is promised. No paid fallback, registration, billing account or payment method is activated by SeismoAI.

## Mapillary — preferred street viewer and coverage

- Purpose: genuine perspective/360 photographs, sequence navigation and viewport vector coverage. MapillaryJS4.1.2 is MIT software; this does not replace imagery/API terms.
- Cost/authentication: [provider FAQ](https://help.mapillary.com/hc/en-us/articles/8348198426396-Mapillary-FAQ) describes free access for all use cases. Requires your own **browser client token** and free developer registration. No private app secret/user token belongs in NEXT_PUBLIC variables.
- Limits: quotas and application access are provider-controlled; no universal numeric quota verified. SeismoAI submits a50m/30-result search, fetches at mostfive sequence metadata entries and limits SDK cache depth. Coverage is viewport-loaded, not downloaded worldwide. Errors remain visible; no paid provider is substituted.
- License/attribution: imagery is shared under [CC BY-SA](https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data); preserve contributor, source and license links and native viewer/map attribution. API-derived data can have separate applicable terms. Commercial use is not prohibited by CC BY-SA, but API terms and attribution/share-alike obligations still apply.
- Caching: native viewer handles on-demand images; SeismoAI does not create an imagery archive/proxy or bulk redistribute photographs. Public token appears in browser vector-tile requests by design. Never paste another application's token.
- Configuration: create a free application at [Mapillary developers](https://www.mapillary.com/dashboard/developers). Obtain its **client access token**. For Compose, put `NEXT_PUBLIC_MAPILLARY_ACCESS_TOKEN=YOUR_OWN_CLIENT_TOKEN` in repository `.env`, then `docker compose build web` and `docker compose up -d --wait web`. Native Next development reads `apps/web/.env.local`; restart the web process. The token is a build-time public variable. Existing science/map functionality works with it empty.
- Documentation: [MapillaryJS](https://mapillary.github.io/mapillary-js/docs/), [official MapLibre/API demonstration](https://github.com/mapillary/api-demo). Authenticated developer API docs require login. This session has no own token, so authenticated Mapillary image/coverage rendering has **not been live verified**.
- Alternatives: KartaView and Panoramax below, or existing geographic map.

## KartaView — keyless street photographs

- Purpose: nearby processed photographs and source-sequence navigation; ordinary PLANE images are explicitly perspective images, not spherical panoramas.
- Cost/authentication: read-only public canonical `https://api.kartaview.org/2.0/photo/` currently responds without a key. No billing configuration. Historical `api.openstreetcam.org` failed TLS hostname validation; TLS was not disabled.
- Limits: no current numeric provider quota could be verified. Local safeguard:90 metadata attempts/hour, one outstanding external request, minimum0.5s spacing,30 nearby rows within250m, at mostthree source sequence ranks. Empty/missing ranks remain gaps. Responses with application errors or locations outside the true WGS84 radius are not accepted as evidence of no imagery.
- License/attribution: official [documentation](https://kartaview.org/doc/) / [terms](https://kartaview.org/terms), and [official website source](https://github.com/kartaview/openstreetcam.org) inspected. Published source terms describe CC BY-SA4.0 with © Telenav and OpenStreetCam Contributors. Source age/JS-only current terms limit verification; recheck current terms before redistribution/commercial deployment. No additional unrestricted commercial rights are asserted.
- Caching/privacy: local metadata cache5minutes, up to500 disposable files; no server image archive/proxy. Only FINISHED+BLURRED provider-processed assets are accepted; no original unblurred file, deleted sequence, face identification or blur reversal.
- Configuration: none. Choose KartaView explicitly or Auto in Street Explorer. Browser loads the provider's processed photo URL directly.
- Actual checks: nearby records returned in Manila, Jakarta, Berlin and San Francisco. Selected Davao/Paris probes returned no usable positions. Manila storage image delivery timed out here despite valid metadata; metadata availability does not establish photograph delivery. UI offers another provider/map. Results are bounded samples, not country coverage claims.
- Alternative: configured Mapillary; keyless Panoramax; detailed geographic map.

## Panoramax — additional keyless public imagery

- Purpose: [documented STAC federation](https://docs.panoramax.fr/) nearby image discovery and explicit prev/next collection links. Some images are genuine equirectangular360 panoramas; others are perspective photographs.
- Cost/authentication: public `https://api.panoramax.xyz/api/search` read access works without credentials/billing. Individual participating instances control service availability. No upload/registration required.
- Limits: no universal federation/instance quota verified. Local90 attempts/hour, minimum0.5s spacing,30 rows/bbox (at mosttwo date-line boxes),250m actual WGS84 radius, three sequence positions. No bulk world imagery download.
- License/attribution: item-specific license and producer credit are preserved. This adapter currently accepts **public, processed, ready CC-BY-SA-4.0** records only. Unsupported licenses/asset hosts stay unavailable. Commercial use under CC BY-SA must satisfy attribution/share-alike and other applicable rights. Source licensing is not inferred from the software license.
- Caching: metadata5minutes, shared500-file cache cap; browser loads only the selected processed2048px SD asset. No HD/original archive or server photo redistribution. Public instance asset hosts are allowlisted; unsupported hosts are an honest coverage limitation. Provider processing/privacy protections are retained.
- Configuration: none. Select Panoramax, or Auto after other providers. The360 viewer lazy-loads Three.js0.134.0 (MIT; same compatible version used by MapillaryJS), renders only on interaction/resize, caps pixel ratio1 and disposes texture/geometry/WebGL resources on exit.
- Orientation: panorama rotation is relative. We do not claim calibrated absolute bearing or overlay fault traces on photographs. Source azimuth/pitch/roll remain metadata. The overhead minimap displays real geographic bearings independently.
- Actual check: Paris declared360° image7e633654-2ea3-4de9-a06b-ceaf83265fa8, captured2025-12-02T14:01:14.560000+00:00, producerLejun, processed SD deliveryHTTP200/274,365bytes/CORS*. Further rendered results in PROGRESS.md. This is historical imagery, never live video.
- Alternative: KartaView/configured Mapillary/geographic map.

## Nominatim / OpenStreetMap — explicit address search

- Purpose: submitted country/city/street/address lookup; existing bundled place search and coordinate entry remain offline alternatives.
- Cost/authentication: public search endpoint currently keyless, no billing; no availability guarantee. Follow [usage policy](https://operations.osmfoundation.org/policies/nominatim/).
- Limits: public service absolute maximum1request/second per application; SeismoAI enforces cross-process1.1s spacing,60 uncached attempts/hour and five results. **No public endpoint autocomplete**: external requests occur only after submit. Identifying SeismoAI User-Agent, explicit coordinate validation and no large/bulk queries.
- License/attribution: © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright). Commercial use is subject to ODbL and usage policy, not a guaranteed public hosting entitlement.
- Caching/privacy: allowed query caching up to one day; user labels are never sent. Explicit submitted text necessarily goes to Nominatim. Local query cache and budget files reside in ignored `.cache/street-services`, mounted persistently into the API. Deleting that folder removes local search metadata; saved locations remain in browser localStorage until removed there.
- Configuration: none for personal interactive use. Larger/shared deployments must use an appropriately hosted compatible geocoder rather than overload the public endpoint.
- Alternatives: bundled locations, coordinate entry, properly self-hosted Nominatim.

## Existing scientific/geographic sources

OpenFreeMap/OSM/OpenMapTiles geography, NASA historical imagery, GEM surface traces, Bird PB2002 and optional INGV EFSM20 retain their existing providers/licenses and separate scientific meanings. USGS public data remains the catalog source. See DATA_SOURCES.md, docs/FAULT_COVERAGE.md and apps/web/public/maps/LICENSES.md. No new commercial satellite, geocoding, Google Maps/Street View, Mapbox or LLM service is introduced.

All external imagery/search requests disclose geographic queries to their providers. Saved personal location names stay local. No photo is used to infer damage, structural safety, soil/Vs30 or exact earthquake occurrence. Missing imagery/geometry/forecast evidence stays unavailable.

Final implementation evidence: complete31-check rendered suite passed, with real Paris360 and Berlin perspective photo delivery/sequence/phone/theme checks. Karta storage remained unreachable in the tested paths; metadata availability is reported separately. Authenticated Mapillary still needs the user's own free client token. Public Karta metadata excludes unused original/unblurred asset links; original responses remain only in the bounded ignored metadata cache. Full tests/source/integrity/resource evidence: docs/STREET_EXPLORER.md and artifacts/reports/street-validation.json.

## Agent Office (private development only)

Official bas3line/agent-office0.3.0, MIT. Local visualization/MCP software has no service fee, account or API key requirement. Codex sessions reuse the existing ChatGPT login and consume its applicable usage allowance; concurrency can consume more usage. No separately billed API provider, cloud sandbox, sign-in copy or public exposure is configured. No external transcript cache/upload is enabled. Native configuration/control remains pending under the managed filesystem policy; see docs/agent-office/WORKFLOW.md.
