# Street Explorer handoff

Verified Street Explorer milestone2026-11-28 local; backend145/145 and rendered31/31 passed. Preserve the existing single MapLibre engine, all training inputs/artifacts and issued forecasts. No retraining or new forecast issuance is necessary for imagery.

## Architecture and actual scope

`earthquake-map.tsx` keeps its map/globe mounted, stores the pre-entry camera/projection, changes it to a detailed overhead view and uses that same renderer as the minimap when a photograph opens. Exit disposes the imagery viewer and returns to the image coordinates with original projection/layers/event selection. Existing scientific source layers retain separate inventories/licensing. Style reload restores scientific/photo/location sources. Only provider-supplied building render heights are extruded by optional3D city view; no engineering accuracy is asserted. Raster styles have no building source.

Lazy `street-explorer.tsx` manages an original restrained viewer/panel interface. MapillaryJS4.1.2 handles configured perspective/panoramic sequences. Keyless KartaView supplies FINISHED+BLURRED photographs; a failed photo server stays visibly unavailable. Additional Panoramax public STAC images use reviewed licenses/asset hosts and processed2048px assets. Explicitly declared equirectangular360 photographs render through lazily imported Three0.134.0, with pointer/touch/arrow-key rotation, zoom, reset and WebGL cleanup. It renders on demand, not an animation loop. No speculative geological overlays are drawn on photos; Panoramax absolute view alignment is uncalibrated and labelled accordingly.

`street-providers.ts` exposes discovery/search/metadata/sequence/navigation/credit/status operations. Only configured Mapillary has a genuine vector coverage layer. Keyless services show actual bounded image positions; no invented road coverage. Auto tries Mapillary→KartaView→Panoramax metadata; photo delivery can still fail, with explicit alternate-provider/map controls. Historic comparison shows two actual returned capture positions/dates/credits and WGS84 offset. It is a bounded sample, not an exhaustive historical inventory or damage comparison tool.

`street_services.py` fixes all metadata destinations, bounds responses4MiB, limits requests90/hour/provider (geocode60), serializes public requests and uses persistent spacing/budgets. Atomic ignored local metadata cache5minutes (geocode24hours), up to500 disposable files; corrupt disposable entries are replaced on a valid response. No server image proxy or original imagery archive. Karta sequence source indices are never mistaken for page offsets. Date-line bbox splitting and actual WGS84 radius validation reject unrelated records. Unsupported licenses/hosts stay unavailable. Public Nominatim searches are explicit submit only, identifying UA,1.1s spacing, no autocomplete. Private saved labels are never sent.

`street_profile.py` queries bounded indexed observations (10,000 candidates/100 displayed) using actual point/radius, WGS84 final filtering, selected days/magnitude and origin≤now. Truncation is disclosed; counts are descriptive, not completeness/physical rate-change claims. Up to48 ten-minute coordinate/config caches and a single calculation lock bound resource use. Global GEM/PH116 geodesic proximity remain separate from EFSM20 modeled edges. Plate context is PB2002. The forecast tab verifies the original archived payload hash and whole-cell geography/expiry; no radius probabilities are summed or invented. Site hazard/elevation/soil/Vs30/GMPE remain honestly unavailable. Structured read-only assistant refuses structural safety/exact prediction; all answers retain query/hash/references. Street section endpoint generates WGS84 endpoints for the existing observed-depth explorer; no fictional subsurface geometry.

## Verified evidence

- Supported complete Python suite: **145passed in15.068s**, zero skips/failures/errors, `street-python-final.xml`. Final complete software-Chromium suite: **31/31passed in316.956s**, zero skips/failures/flakes, `street-browser-final.json`. Final `make lint` passes Ruff/ESLint/TypeScript; API/worker/web/e2e production builds and3100/8000 health checks pass. Native `timeout25s make test` repeats the known host socket stall(exit124), not a pass. Docker production dependency audit reports zero vulnerabilities at this check, not a general security certification.
- Actual rendering: Paris360 load/drag/key rotation/reset/next image, Berlin perspective delivery/zoom, source dates/credit and native attribution expansion, same retained map/camera/selection across themes/projections, image-coordinate scientific queries, selected earthquake distance, scoped local observations, provider failure/no-token/no-photo states, Davao fault/assistant, Pacific fallback, tablet/phone and200% CSS text-scale. This text-scale test is not a claim of complete accessibility certification. Actual screenshots in artifacts/reports were visually inspected. No production photos/data/forecasts mocked.
- First full run30/31passed; phone information drawer intercepted entry. Focused4/5then found a collapsed-phone photo flex defect. Both fixed without force clicks or weakening height assertions. Intermediate JSON, resources and real failure screenshots/context retained. Final native controls remain accessible and metadata/credits no longer crowd the photo.
- Six actual250m metadata probes: Manila21Karta/0Panoramax; Davao0/0; Paris8/18; Berlin29/2; Jakarta28/0; Pacific0/0. Actual Paris and Berlin Panoramax processed JPEG deliveryHTTP200; browser decoded/rendered these real photographs. Tested Karta storage in Manila/Paris/Berlin/Jakarta timed out despite valid positions. These are bounded historical probes, not city/country coverage or delivery guarantees. Reproducible stage/query/source/asset hashes: data/manifests/street-services-verification.json. No own Mapillary token is configured, so authenticated Mapillary viewing/coverage is implemented but **not live verified**.
- Read-only live API validation passes actual Manila/Davao/Paris/Pacific profiles, WGS84 distances/future exclusion, exact calculated nearest trace endpoint, unchanged whole-cell forecast gates and300.00000000000097km polar/date-line section. Explicit Davao City Hall search returns two real OSM results from the cache; no autocomplete. At the selected M4.5+/50km/ten-year interval, counts0/18/0/0 describe the acquired catalog, not completeness or safety. Report: street-api-validation.json.
- Final integrity: SQLiteOK; zero synthetic production rows; all29,245 original IDs, four issued forecasts/digests,19 model/experiment hashes,162 historical raw hashes/57Parquet and original geology retained. Snapshot309,701events/310,285source representations; routine sync may revise counts. No training, candidate metric, model promotion, forecast issuance or predictive improvement for imagery. Corrected RF/reference and active legacy pointer remain separate and unchanged.
- Resources: one browser worker/two renderer processes, two CPU cap/1GiB configured test-container cap; measured peak1,074,798,592bytes (about1GiB), zero OOM/oom_kill. Post-test machine snapshot7,619.3MiB RAM/2,914MiB available,2,594.1MiB swap used,115.07GiB free disk. These are explicitly scoped measurements, not whole-laptop peak or a diagnosis of the earlier shutdown. Full machine evidence and hashes: artifacts/reports/street-validation.json.

## Continuation and testing

```bash
docker compose --profile worker up -d --wait api web worker
# Metadata check reuses complete stages; --refresh is explicit:
docker compose run --rm --no-deps --volume "$PWD:/workspace" --workdir /workspace api python -m scripts.verify_street_services
make lint
timeout 25s make test
# Supported full tests, isolated fixtures:
docker compose run --rm --no-deps --volume "$PWD:/workspace" --workdir /workspace api python -m pytest -q --junitxml=artifacts/reports/street-python-final.xml
# Build sequentially after relevant source changes; no training:
docker compose build api
docker compose build web
docker compose build worker
docker compose --profile worker up -d --wait api web worker
docker compose build e2e
docker compose run --rm --no-deps --volume "$PWD/apps/web/tests:/app/tests" e2e npm run test:e2e
.venv/bin/python scripts/validate_global_integrity.py
.venv/bin/python scripts/checkpoint_source.py "Verified Street Explorer source milestone"
```

No connector browser was available after skill-guided discovery/troubleshooting; established one-worker software-Chromium supplies actual rendering. Never replace provider photos with mocks to claim live verification. Synthetic responses are isolated failure/privacy/security tests only. Provider registration/client token can only be supplied by the user; exact zero-cost setup is in FREE_SERVICES.md. No credentials from demos or other apps.

## Remaining scope

Authenticated Mapillary live validation requires own free client token. KartaView image delivery may remain provider-unavailable. No promise of complete street/country/historical imagery coverage, calibrated Panoramax absolute orientation, drag/drop street marker, automated image damage interpretation, local hazard/soil/liquefaction/tsunami acquisition, validated GMPE/site scenario calculation or measured slab geometry. Existing unsupported scientific configurations remain unavailable. Camera projection/selection/themes and geological/model integrity passed final regression. Advanced unimplemented items remain research backlog, not working claims.

### Scope and phone corrections

The first full rendered run passed30/31; the default phone drawer intercepted the entry control. Its placement and Street's internal scrolling were corrected without force clicks. Street's local radius/time/magnitude query now exclusively drives its observed-earthquake overlay; broader workspace event/density visibility is temporarily suppressed and restored on exit. This avoids drawing events from two hidden filter scopes. Radius, shortest fault-distance connection and calculated nearest trace endpoint have distinct styles; calculated points are not presented as earthquake observations. Persistent failure artifacts and measured test-container resources are now recorded.

The local overhead view is Mercator and cannot provide a detailed polar street basemap beyond its native latitude extent; geodesic queries/cross-sections still validate polar/date-line coordinates, and the existing global globe remains available. Public imagery availability is independently limited. No station-specific profile list, measured local geology/soil/hazard layer, point ShakeMap sampling or validated scenario calculation is newly claimed. Existing monitoring station layers remain independent source context.

## Opening and troubleshooting

Open http://localhost:3100/map and select the footsteps control. **Panoramax** is the currently verified keyless provider; choose a returned real image. Paris48.85702,2.35313 and Berlin52.52,13.405 supplied actual tested images. For Davao/Manila, bounded community coverage and provider failures may leave the geographic/scientific view available without photos. Configure your own free Mapillary client token only if you want that provider (FREE_SERVICES.md); rebuild web because public variables are compiled at build time. Never supply a private app secret.

No photographs: inspect provider reason, try another point/provider and retain scientific context. A failed imagery request does not establish absence of imagery/faults/earthquakes. Public provider local budgets persist in the ignored query cache; retry later rather than bypass limits. Public address search requires at least three non-whitespace characters and explicit submit. Metadata cache can be removed for privacy independently of browser saved locations; do not delete scientific data/model artifacts.

Do not start native make dev while Compose occupies3100/8000. Choose one runtime; to switch, stop only these project's services, then make dev. No bootstrap or training is required to resume this milestone. Authenticated Mapillary, broader imagery delivery/coverage, calibrated absolute orientation, optional drag/drop and advanced measured site/hazard/scenario data remain the next separately testable tasks. No new public model may be promoted for a visual upgrade.

Additional verification limits:3D city mode controls/source-height notice were exercised, but detailed building extrusion geometry was not independently inspected/validated in this milestone. The bounded two-capture comparison interface is implemented but was not separately exercised in the rendered suite; comprehensive historical image comparison remains a follow-up check. These are not claimed fully verified advanced capabilities.

## Verification recovery v2

The office milestone corrected filename-only service-probe resume. New runs pin exact queries, providers and source-code hashes, register immutable stage hashes and recover a committed stage before pointer update. Legacy eight stage files/original manifest remain historical verified evidence; they are preserved and a normal verifier invocation now exits2 before HTTP because those files lack v2 identities. Do not repeatedly refresh to resume development. An explicitly authorized new live probe uses `python -m scripts.verify_street_services --refresh`, writes a separate runs-v2 namespace and preserves older manifests/pointers. This is service functionality testing, not scientific model training or new coverage/forecast evidence.
