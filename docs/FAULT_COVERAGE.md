# Fault inventory coverage handoff

The user correctly observed countries with no visible fault traces. This follow-up audited source presence and corrected display omissions without inventing missing geology or retraining models.

## Source findings

The current GEM harmonized reference retains 9,310 default fault/unclassified traces. Original full-resolution line intersections with 177 generalized Natural Earth country land polygons show 106 with records and 71 with none. These are source-presence counts, not national completeness or hazard assessments. Country boundaries omit offshore areas and some islands; overlapping source interpretations are counted separately. The provider itself documents uneven coverage. Countries such as South Africa, South Korea, Malaysia, Iceland and the United Kingdom have no intersecting GEM traces in this acquisition. Canada and Indonesia have some records, but no completeness established.

INGV EFSM20 offers a public, licensed continental fault-source model. The new optional layer contains 1,248 original crustal-source top-edge projections, acquired with original query/time/checksums and CC BY4.0 notice. Edges can be buried and must never be relabeled as measured surface fault traces. Iceland has eight such model sources intersecting land, while its GEM trace count stays zero. Other global gaps remain. See DATA_SOURCES.md and docs/licenses/EFSM20.md. Author-host AFEAD downloads timed out; the inspected Indonesian compilation had no verified reuse license. Neither was ingested.

## Implemented behavior

- Global Fault Explorer: expand **Fault coverage by country**, select a country, inspect actual acquired source intersections and open its Country Intelligence page. Missing inventory is unknown, distinct from zero acquired traces.
- Country Intelligence: explicit partial/missing fault support; GEM visible by default; separate EFSM20 model count and optional model layer automatically enabled where actual intersecting sources exist.
- Existing map and source traces preserved. Bounded viewport trace queries now request at most 12,000 instead of 2,000; current default inventory fits. Truncation, zero records and active movement filters are explained.
- Layer manager: optional **European fault-source models (EFSM20)** is independently toggleable and has opacity, dashed theme-aware styling, attribution, legend and click inspection of actual source codes/parameters. No invented fault names. Model-capacity magnitudes are not future predictions.
- EFSM20 does not participate in GEM proximity/bands or forecasting. No database migration, training, artifact change or protected catalog redownload.

## Reproduce or resume

```sh
make geology-europe # reuse and verify valid local raw inputs; download only if absent
make lint
docker compose run --rm --no-deps --volume "$PWD:/workspace" --workdir /workspace api python -m pytest -q --junitxml=artifacts/reports/fault-coverage-python.xml
docker compose build api
docker compose build web
docker compose build worker
docker compose --profile worker up -d --wait api web worker
docker compose build e2e
docker compose run --rm --no-deps e2e npm run test:e2e
.venv/bin/python scripts/validate_global_integrity.py
```

Open http://localhost:3100/faults or http://localhost:3100/countries?country=ISL and refresh previously opened tabs. Native `make test` has a known host async/socket restriction; the full suite is tested in the Docker command above. No tests should use the production database for synthetic fixtures. Run builds/browser jobs sequentially on the 8GB host.

## Remaining work

Acquire additional licensed regional active-fault trace inventories; retain source version/scale/uncertainty and conflicts. Do not promise all-country completeness. A verified source-specific absence, a hidden layer and a filtered/truncated query are different states. None establishes that an area is free of earthquake faults or shaking.

Validation results and screenshots are recorded in PROGRESS.md after execution.

## Verified outcome

Full final Python suite: 115 passed in 12.73s. Complete final rendered browser suite: 22 passed in 234.584s, no skips or flakes. Final light/dark/tablet screenshots visually inspected. `make lint`, all production builds, seven actual new API probes and the protected dataset/model/forecast integrity audit passed. Native `make test` reproduced the existing host async/socket timeout; the documented Docker suite is the passing runtime. Raw EFSM20 acquisition was reused with original timestamps/checksums. No scientific model was retrained. Reports: `artifacts/reports/fault-coverage-validation.json`, `fault-coverage-python-final.xml`, `fault-coverage-browser-final.json`, `fault-coverage-api-validation.json`, `global-integrity-validation.json`.

The display/coverage-reporting follow-up is complete. Worldwide surface-fault inventory completion remains an open data-acquisition/reconciliation task; the European model supplement does not establish completeness.
