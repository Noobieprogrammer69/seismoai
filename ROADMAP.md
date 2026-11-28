# Roadmap and acceptance criteria

| Phase | Implemented and verified | Remaining |
|---|---|---|
| 0 Research | Environment inventory, official USGS/EarthScope/FDSN sources, scientific references, resource profile | Independent seismologist review |
| 1 Real data | Automatic historical acquisition to 1900, 29,241 real events, provenance, unknown-depth preservation, actual incremental revisions, Parquet | Source deletion/retraction reconciliation, authorized additional catalogs |
| 2 Monitoring | FastAPI, 15 dashboard routes, filters, charts, MapLibre markers/clustering, station metadata | Long-running uptime and accessibility audit |
| 3 Statistics | Historical/Poisson/smoothed/recent-rate baselines, GR diagnostics, separate Omori fit | Full spatial ETAS and secondary triggering, dedicated Omori out-of-sequence backtest |
| 4 ML | Four actual sklearn models, calibration, chronological holdout, validation ensemble, feature importance | XGBoost/LightGBM, nested tuning, region transfer, independent replication |
| 5 DL | Actual GRU/LSTM/TCN training and reload, small Transformer architecture tests, loss curves, CPU checkpoints | Resume-from-checkpoint orchestration, autoencoder, CUDA testing |
| 6 Hybrid/research | Learned weights, baseline comparison, blocked intervals, frozen-model delay sensitivity, DBSCAN/Isolation Forest, immutable archive | Prospective skill, official pyCSEP tests, waveform model training |
| 7 Application | Administrative auth, bounded jobs, API rate limits, local scheduler, Docker, VS Code tasks, exports, backups | Multi-user auth, distributed worker/rate limiting, live per-epoch streaming |
| 8 Validation | Executed Python tests, build/type/lint, actual catalog→training→forecast→API integration, browser iteration | Full PostGIS deployment test, independent scientific/security reviews |

Initial working acceptance: real data in database; working incremental sync; UI and map show real observations; evaluated baseline plus trained ML and neural artifacts; chronological backtest and leakage tests; real archived forecasts; reproducible commands and honest missing states. Browser acceptance requires final successful Playwright execution, recorded in PROGRESS.md and the development report.

Research priority: preserve a prospective catalog/revision archive; pre-register fixed configurations; establish cell/period completeness and magnitude-homogenization assumptions; test full spatial ETAS; compare models on independent prospective disjoint windows. Do not expand architectures before these checks.

## Geographic UI redesign

Implemented map-first monitoring/forecasting, detailed free vector geography, linked selection, resizable inspector, saved views, local place/country search, supported layer controls and metadata, bounded CSV/GeoJSON exports, family/experiment research tabs, UTC historical date filters, compact source/status tables, dark/light design tokens and persistent preferences. Final verification and source provenance are recorded in PROGRESS.md and docs/design/REDESIGN_AUDIT.md. At that milestone fault/plate overlays were unavailable; subsequent licensed reference ingestion is recorded below. Satellite/terrain remain unavailable.

## V2 recovery milestone
Implemented: readable typography/density; complete system-aware themes with map-state preservation; reporting-delay-aware split purge; calibrated classifier/count consistency; incumbent-protecting promotion; regional likelihood ETAS with secondary simulation; negative-binomial and residual count candidates; enriched RF ablation; actual recurrent point-process and GRU experiments; location intelligence/saved places; observation replay; versioned immutable verification/journal/performance pages. Completed real V2 experiment was recovered, not repeated.

Recovery controls now include atomic saves, feature generation commits, persistent jobs, model-stage/checkpoint resume with RNG state and previous-epoch fallback, resource gates and software browser rendering. Independent prospective evaluation still awaits expired disjoint windows. Priorities next: completeness/magnitude-quality audit, fresh preregistered test period, replicated ETAS/NPP benchmark, properly validated multi-horizon/joint-radius forecasts, then additional covariates/GMPE/waveforms. No upgraded method has beaten the corrected RF reference in this run.


## Navigation / geological intelligence milestone
- Implemented distinct computed Overview and full Explorer, grouped navigation, persistent Simple/Advanced modes, accessible term explanations, Knowledge Center and clearer archived forecast interpretation.
- Acquired and tested GEM Philippines faults (116), PB2002 boundaries (241), source metadata, contrast outlines, labels, hover/selection, layer opacity, fault catalog filtering/comparison, WGS84 trace distances and approximate geographic bands.
- Existing map provider, catalog, model artifacts and forecast journal preserved; no retraining for these changes.
- Remaining: permitted detailed PHIVOLCS updates, authoritative province/municipality inventories, catalog-scale mapping-uncertainty quantification, local trench/slab geometry, volcano/focal-mechanism overlays, GNSS, waveform picking and validated ground-motion scenarios. These are not represented by approximate or invented layers.

## SeismoAI Global implementation sequence (2026-11-27)
1. Protect original catalog/model artifacts and corrected RF reference; audit resource limits and independent comparison protocol.
2. Native MapLibre globe/flat switching, real global basemaps, globally bounded monitoring and dateline/polar tests.
3. Separate global GEM reference catalog/simplified display, constituent interpretation controls, PB2002 polygons/boundaries; preserve Philippines constituent.
4. Bounded resumable 1970+ M4.5 global acquisition, partitioned storage, catalog-quality diagnostics and Country Intelligence; no completeness assumptions from download floor.
5. Prospective preregistered competition, aftershock benchmark/uncertainty improvements and coherent catalog-simulation regional probabilities; no automatic global model transfer.
6. Underground geodesic cross-sections and documented Slab2 integration; hypothetical OpenQuake shaking laboratory; historical as-of forecast examination.
7. Bounded waveform workbench/SeisBench licensing and regional evaluation; controlled hybrid AI/ablation and EarthquakeNPP replication; grounded query/template assistant.
8. End-to-end geographic/scientific/accessibility checks and checkpointed handoff. Expose only functioning workspaces.

The ten scientific recommendations remain separate acceptance tracks: (1) catalog quality, (2) prospective competition, (3) stronger aftershock/ETAS, (4) coherent joint location forecasts, (5) underground geology, (6) shaking scenarios, (7) forecasting replay, (8) waveform analysis, (9) controlled hybrid research, (10) grounded assistant. Mark each implemented/tested or remaining explicitly; no architectural name is evidence of skill.

### Verified Global milestone
- Completed/tested: native globe/2D, global recent monitoring and fixed 1970+ M4.5 backfill, global mapped fault inventory/plate polygons, interactive geodesic proximity, Country Intelligence, descriptive Catalog Quality, observed 2D underground sections, worldwide candidate aftershock/conditional Omori workspace, grounded assistant, frozen prospective competition with fresh-data scoring gate. 98 Python tests /19 full browser checks pass; all protected models and original forecasts preserved.
- Next scientific priority: independent catalog-quality assessment and reviewed fixed prospective protocol; gather real future outcomes. First window is not eligible before December 12, 2026 UTC. No premature winner or automatic model promotion.
- Next implementation slice: independent aftershock-sequence benchmark, boundary/background sensitivity and full decay-parameter uncertainty. Preserve current RF and frozen competition inference; intentional changes require a new protocol. Slab2 and an isolated, validated OpenQuake model follow; do not expose an unimplemented simulator.
- Later: revision-aware historical forecasting examination, bounded actual waveform/picking workbench, EarthquakeNPP author replication, controlled geological/deformation ablations and independently evaluated new regions. Complete scope/commands: docs/GLOBAL_UPGRADE.md.

## Country fault-coverage follow-up

- Implemented: source-presence audit for all acquired country polygons, explicit source gaps and unavailable states, country deep links, visible country fault layers, viewport truncation/filter explanations and bounded 12k trace requests.
- Implemented: independently acquired/provenanced INGV EFSM20 optional model-context layer, actual source selection, opacity, source/parameter inspector and theme-aware dashed styling. Model edges remain separate from mapped surface traces, proximity analysis and forecasting.
- Remaining: acquire and reconcile additional licensed regional **mapped active-fault trace** inventories, preserve conflicting source interpretations, track mapping scale/date/uncertainty, and test new sources before exposure. AFEAD author-host download was unavailable in this session; no reuse license established for the inspected Indonesia compilation. Worldwide completeness remains unestablished.

## Next-generation Earth workspace — 28 November 2026 local

Ordered product roadmap and actual classification: docs/NEXTGEN_AUDIT.md.

1. Audit/protect/reproduce the corrected RF inference and all saved held-out metrics without refitting. Preserve the frozen competition and untouched future evaluation windows.
2. Coordinate Surface, Geology, Underground, Forecast and Historical tools inside the existing single-renderer Explorer; add scientific/custom local layer presets, contextual controls, event/mode deep links and compact workspace navigation/command search. Only expose functioning modes.
3. Bounded official ComCat event products, local origin-revision history and structured event stories; distinguish acquisition from provider publication/update. Published hazard must remain separate from occurrence forecasts; GEM hazard/Slab2 investigated, not yet integrated.
4. Independently reviewed catalog-support/availability assessments, fresh preregistered prospective evidence, independent aftershock-sequence tests and parameter uncertainty. No automatic public model promotion; require user approval for a new public model.
5. Governed resource-aware experiment scheduling and ablations with development/calibration/selection/fresh evaluation separation; three actually verified execution profiles before claiming GPU capability.
6. Licensed Slab2 subsets, independently tested OpenQuake GMPE laboratory, strict historical forecast examination and bounded waveform/phase-picking workbench.
7. Contextual deterministic Copilot, local research notebooks/projects, equivalent-definition location comparisons and structured exports. Do not expose mock research pages.
8. Whole-product rendered, scientific, accessibility, resource/recovery and security checks with reproducible reports/checkpoints.

Current implementation/verification is recorded in PROGRESS.md; this list is not a claim all phases are complete. Worldwide fault mapping and forecast validation remain incomplete.

### Next-generation milestone status

Implemented: coordinated five-mode Explorer with one renderer; validated local layer presets; bounded observation playback and geodesic depth tools; official ComCat product metadata and local revision history; event links/stories; consolidated navigation and command search. Saved RF inference/metrics reproduced without retraining. Completed a resumable five-case frozen-ETAS development comparison; mixed results and insufficient evidence, no promotion. Full rendered refinement results are recorded in PROGRESS.md. Remaining work stays ordered as in docs/NEXTGEN_AUDIT.md; no hazard/Slab2/GMPE/phase-picking or autonomous public promotion placeholder is exposed.

## Earth-to-street vertical slice

- Implemented: shared-map Street Explorer, Mapillary optional-client integration, keyless KartaView/Panoramax abstraction, source-declared360 and perspective viewing, bounded sequence navigation, actual date/credit/coordinate-offset metadata, image-coordinate earthquake/fault/plate profile, scientific explanations, archived whole-cell forecast gates and observed-depth handoff. Real Paris360 and six actual point probes verified; final rendered regression/visual refinement in progress (PROGRESS.md).
- Remaining: own-token authenticated Mapillary verification; broader provider delivery/coverage evidence, calibrated absolute Panoramax view alignment, optional drag/drop selector, fuller instance/license support, exhaustive historical collection search, authoritative local hazard/site/Slab2 integration and validated scenario-model handoff. No new forecast model should be trained merely for photographs.

- Street milestone verified:145backend/31browser checks pass; real Paris360/Berlin perspective plus Davao scientific/no-photo and Pacific fallback inspected. Phone drawer/collapse and local-versus-global observation scope fixed. Scope, exact continuation commands and remaining provider/scientific work: docs/STREET_EXPLORER.md. Model training/forecast skill unchanged.

## Agent Office development workflow

Official pinned local observer and actual Codex subagent visibility are implemented/rendered. All nine project roles are now installed/exposed; specialists execute sequentially in the Atlas sprint. Native Office hire/terminal/approval acceptance remains unverified. Durable task ownership/reviews, private logs and conservative scheduling passed independent tests, including interruption/reboot/PID-namespace recovery. First specialist task: identity/hash-safe Street verification recovery, independently reviewed and included in the225-check full regression. Final integration evidence is recorded in PROGRESS.md and docs/agent-office/MILESTONE.md. Remaining scientific and UI backlog is seeded only for audited gaps, not nine simultaneous workers. Office cosmetics, embedded custom task UI and upstream code-mode activity heuristics remain follow-ups.

## Atlas first product sprint — 28 November 2026

Bounded implementation tasks address observed weaknesses: saved-location future-origin exclusion, removal of unattended fitting/promotion from the ordinary scheduler, truthful global/regional overview labels, source-bound archived forecast recovery with absolute UTC validity, and source-attribution layout. Cold-start QA also drives a separately reproduced Region-readiness safeguard and actual-response browser waits. Actual native specialists audited globe/Street/geology, backend, data provenance, saved forecasting, security/resources and scientific evaluation. Rendered failures/corrections and independent review status are authoritative in `docs/agent-office/SPRINT_20261128.md` and the task ledger; implementation alone is not completion.

Next order after independent integration: API-003 fixture-backed upper-time cutoffs in Underground/quality; derive acquisition-scope warnings from actual queries and separate restored processing/acquisition clocks; finish real Street two-capture/building acceptance; preregister development-only RF feature ablations and collect untouched prospective outcomes; then a licensed scientifically reviewed Slab2 subset. Broad API query-cost limits and new regional completeness assessment remain separate scoped work. No new pages, paid dependencies, global/street forecast authorization or automatic model promotion are needed for these priorities.

Final sprint source acceptance:242container Python/39real browser checks, lint and production builds passed with independent reviews. Runtime restoration is separately Blocked as OPS-004 until actual available RAM reaches the unchanged1500MiB gate; keep the worker paused rather than weaken policy. API-003 remains the next code task after this operational hold.
