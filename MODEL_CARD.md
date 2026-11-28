# Model card

**Model/version:** validation_ensemble / 20261126T140435-189f16. Research only. No endorsement by USGS, PHIVOLCS or another agency.

**Intended use:** offline/online exploration of cataloged M4.5+ occurrence per 3° research cell over seven days in the Philippines rectangle. Not suitable for personal evacuation, construction, tsunami, emergency warning, insurance, or safety decisions.

**Training source:** real USGS ComCat; acquired M4+, warm-up 2015 onward, issue windows from 2016. 13,632 samples. Current catalog: 29,241 events spanning 1901-11-25 01:51:00 through 2026-11-25 08:47:16.394000. Training snapshot contains 29,237 events because four unknown-depth early observations were restored after feature generation; these pre-2015 events do not affect training windows. Original training catalog hash: `5a902ca81efe752daf72bd77b91ad1ef26bc33d7bf01c1814bc7d747f0bcf7f8`.

**Architecture:** four statistical references, four supervised sklearn candidates, GRU/LSTM/causal TCN, Platt calibration, validation-fitted convex ensemble. Selected ensemble member weights and exact metrics are in EXPERIMENTS.md. The ensemble is a probability combination, not a physical model of fault failure. Expected counts combine distributional approximations and require separate count calibration.

**Evaluation:** chronological train/calibration/selection/final-test segmentation; 2,736 final-test cell-windows, 425 positive. Selected model Brier 0.08253, log loss 0.26153. Stationary Poisson Brier 0.08917. Results are retrospective, one-region exploratory findings, not externally replicated skill.

**Limitations:** unknown original publication times, preferred-solution revisions, incomplete historical catalog, mixed magnitudes, unverified cell-wise completeness, coarse rectangular grid, class imbalance, limited independent time windows, calibration/early-stop reuse, ensemble selection reuse and multiple comparisons. Neural intervals include no improvement. Full ETAS is absent. No validated outputs for other thresholds/horizons.

**Resources:** CPU-only lightweight profile. Actual training/evaluation 8.023 s, ending RSS 611.1 MiB. No peak RAM or GPU speed claim.

**Artifacts:** local artifacts/models/20261126T140435-189f16/bundle.joblib, GRU/LSTM/TCN `.pt` checkpoints, report, test predictions and frozen catalog. Binaries and raw data are ignored by Git. The active pointer records a checksum; only trusted local artifacts may be loaded.

**Governance:** versioned training reports, validated baseline fallback, append-only issued forecasts and explicit rollback CLI. Independent prospective evidence, calibration drift checks across versions and full production governance remain incomplete. Public notifications are disabled.

## V2 recovered experiment — v2-20261126T101650-9d6f32

The completed run survived the shutdown and was hash-checked and reloaded; it was **not retrained during recovery**. Frozen USGS catalog: 29,237 records. Reporting-delay-aware partitions contain 8,136 training, 1,344 calibration, 1,344 selection and 2,736 test cell-windows. The test has 114 weekly windows and 425 positives. Both RF variants use the same corrected partitions/catalog/hyperparameters; only the added features differ.

| Candidate | Test Brier ↓ | Log loss ↓ |
|---|---:|---:|
| historical_frequency | 0.086593 | 0.270600 |
| stationary_poisson | 0.089170 | 0.276765 |
| smoothed_poisson | 0.092550 | 0.307337 |
| recent_rate_mixture | 0.085388 | 0.267449 |
| random_forest_reference | 0.082687 | 0.263006 |
| random_forest_enriched | 0.083056 | 0.263266 |
| poisson_residual | 0.086490 | 0.273081 |
| negative_binomial | 0.088757 | 0.275488 |
| gru | 0.085392 | 0.271953 |
| regional_etas | 0.086010 | 0.269749 |
| recurrent_point_process | 0.099205 | 0.323362 |

No upgraded candidate beat the corrected RF reference (Brier 0.082687). Enriched RF was validation-selected but its test Brier worsened to 0.083056; paired improvement interval versus reference is [-0.001345, 0.000623]. GRU and the recurrent point process did not demonstrate an improvement over the reference. **No statistically meaningful forecasting improvement over the existing corrected RF reference was established.** The active legacy ensemble remains unchanged; original unpurged-boundary scores must not be interpreted as directly comparable fresh evidence.

Regional ETAS converged using 1,261 training events / 533,298 parent pairs (12.66 s fitting). Forecast simulation includes secondary generations, with 128 conditional catalogs per selection/test window. ETAS Brier improves on stationary Poisson's point estimate, but is worse than RF. Its fixed empirical background, Gaussian spatial kernel, finite memory/boundaries, mixed marks and unmodeled completeness remain substantial limits.

Actual lightweight event-process GRU: 973 parameters, seven epochs, 0.681 s fitting. Aggregate-feature GRU: 1,601 parameters, 12 epochs, 1.470 s. Total run 100.158 s including a bounded California protocol probe; ending RSS 572.3 MiB, not peak. Ending memory does not establish maximum hardware demand.

EarthquakeNPP ComCat probe uses 92,263 downloaded real USGS benchmark records, with a shortened 1997–1998 fit and nine weekly 2007 evaluation windows. Neural Brier 0.133965; regional ETAS 0.108573. Both differ from the paper's architectures/protocol, so **this is not reproduction of published scores**. The California data are separate from the Philippine catalog. The first 1995–1998 attempt exceeded the declared parent-pair budget; a subsequent serialization failure was fixed (NumPy integer in the fit report). Those failed logs/checkpoints are preserved.

Only M4.5+/7-day/3° has this completed comparative experiment. New horizon/threshold controls show unavailable or insufficient-evidence states. No final-test tuning or automatic promotion occurred.


### Navigation/geology upgrade
Active model/version, training catalog and forecasts are unchanged. New fault/plate layers provide observational context only and were not used as predictive features. Plain-language probability explanations use actual archived cell values, thresholds, bounds, dates, baseline and model metadata. Regional probabilities are never formed by adding cell probabilities. Simple/Advanced modes disclose different levels of detail over the same data. No new forecasting-skill claim or model training result accompanies this upgrade.

## Global extension and frozen competition
Original model binaries and report hashes remain unchanged; no model was retrained for the globe/geological UI. Global records are excluded from the original regional training export. No worldwide forecasting skill is claimed. The first fixed prospective issue compares 11 preserved methods on the original M4.5+/7-day/3° Philippine configuration; protocol/issue IDs and future verification dates are in docs/GLOBAL_UPGRADE.md. No completed competition outcome or prospective winner exists. Regional ETAS/NPP catalog simulations provide joint rectangular research probabilities only, not validated global/custom-radius forecasts. Active legacy ensemble and corrected RF reference remain distinct. Geology is reference context, not a newly trained predictor.

Final Global preservation audit: all 19 protected model/experiment files match their original hashes; all four original forecast payloads/digests are unchanged. No new training duration or metric exists for this milestone. The existing corrected RF Brier 0.08268709481003933 remains the exploratory historical reference, and no upgraded candidate has demonstrated superiority. Prospective verification defers scoring when the acquisition freshness/scope gate fails; zero competition outcomes exist at delivery.

### Geological coverage follow-up

Country source-presence diagnostics and INGV EFSM20 modeled top-edge context are interface/reference additions. Neither is an input to trained forecasts, and EFSM20 is excluded from mapped-trace proximity calculations. Protected model/experiment hashes and original forecast records remain unchanged. No new forecasting improvement, expanded regional validation or fault-rupture timing capability is established. Worldwide fault coverage remains partial.

## Preserved reference / frozen aftershock development evaluation — 28 November 2026

The corrected Random Forest artifact and calibration in `v2-20261126T101650-9d6f32` reproduce all2,736 saved held-out predictions and Brier **0.08268709481003933**. All11 stored model metric comparisons reproduce with documented floating-point tolerance. Training/calibration/selection/test remain chronologically purged. This previously inspected historical result is exploratory; it does not establish global superiority or fresh prospective skill. No model was retrained, replaced or promoted.

New development-only restricted-ETAS comparison: five separated M6.5+ sequence candidates,100km clipped research radius,M4.5+,64 recursive catalogs each. ETAS versus Gamma-Poisson background Brier:1day **0.191357 /0.181187**;3days **0.172852 /0.407411**;7days **0.174609 /0.246503**. Count errors remain large. Results are mixed and the sample is too small for a statistically meaningful improvement claim. The final held-out period and original prospective competition remain untouched. Full protocol, actual timings and negative findings: EXPERIMENTS.md.

### Street Explorer interface update

No trained artifact, feature definition, calibration, forecast payload or incumbent changed for this upgrade. Images are external geographic context only. Hash-checked original archived cell forecasts may be shown within their original region/validity and explicit whole-cell definition; unsupported radius/street/building/global configurations stay unavailable. Protected-reference reproduction and negative findings from the previous milestone remain authoritative; no new forecasting improvement is claimed. No photograph supports a structural safety classification.

## Agent Office integration

No training, inference or model promotion was performed for developer-office setup and service-verification recovery. The corrected RF reference, actual saved candidate results and negative findings remain unchanged; no forecasting improvement is claimed. Globally monitored catalogs and street imagery still do not authorize unvalidated forecast regions or street/building-scale prediction.

## Atlas product sprint — 28 November 2026

Saved RF inference and all11 archived score comparisons were reproduced by Neural without fitting; Brier remains0.08268709481003933. This is reproducibility of inspected historical evidence, not independent predictive improvement. The active legacy ensemble remains distinct from the corrected research RF. Explorer recovery displays only the validated original Philippine archive configuration and whole cells, with fixed UTC validity dates. Scheduler operation no longer schedules fitting/promotion. Scientific review and independent software evidence are linked from `docs/agent-office/SPRINT_20261128.md`; remaining regional/completeness/prospective limits continue to apply.

Independent source review adds a reporting-gap branching omission to the frozen aftershock development benchmark's limitations. Its five-sequence mixed scores do not establish aftershock superiority or justify promotion. Correcting that experiment requires a new identity/protocol; frozen competition gap simulation and all model artifacts remain unchanged.

Final protected integrity reconfirmed all19original model/experiment files and four issued payloads. No feature, calibration or model identity changed. The rebuilt scheduler remains paused below its startup RAM gate; software source acceptance does not imply it has resumed inference/synchronization. See OPS-004.
