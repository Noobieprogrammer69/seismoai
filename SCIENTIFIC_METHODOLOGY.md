# Scientific methodology

## Forecast target

For each 3° rectangular cell in the research region, estimate the probability of at least one **cataloged M4.5+ earthquake** in `[issuance, issuance + 7 days)`. Also report an expected count, with the distributional assumptions stated. Geographic cells have unequal physical areas. Only this evaluated initial configuration issues research forecasts; M3/M4/M5/M6 and 1/30-day controls show unavailable states until corresponding experiments exist.

A catalog probability is not a probability of destructive ground shaking, damage or tsunami. No forecast is an official advisory. Exact short-term prediction is not established; see [USGS guidance](https://www.usgs.gov/faqs/can-you-predict-earthquakes).

## Data and features

Download floor M4.0, default training era 2015 onward, one-year warm-up, issue every seven days from 2016-01-01. Historical 1900 data support descriptive analysis, not a presumption of century-long completeness.

Features: cell latitude/longitude, counts over 1/7/30/90/365 days, neighboring seven-day counts, 30-day mean/maximum magnitude, mean/standard deviation depth, time since event, recent/background rate ratio and 365-day b-value. Missing local summary statistics use declared zero values; a 365-day recency cap and unavailable-b-value zero are modeling choices. Fault distances, GNSS and unacquired covariates are omitted.

Features stop strictly before `issuance - reporting_delay`, with one day as the initial approximation. Future labels cannot change feature values; boundary and sequence-causality tests enforce this. The latest preferred catalog may nevertheless include later revisions. **Historical publication-time and revision availability are not reconstructible in full. Event-time leakage tests cannot eliminate this retrospective limitation.** Frozen-model delay sensitivity tests vary the lag from 0 to 7 days. Truly prospective archives collected after project start are needed for stronger evidence.

Magnitude scales are retained, not falsely homogenized. MAXC estimates the modal incremental magnitude bin at 0.1 units, only with at least 50 events. A truncated M4 catalog cannot establish completeness below the acquisition floor. Spatial/temporal coverage and mixed magnitude types remain concerns. Aki-type maximum likelihood b estimation uses `b = log10(e)/(mean(M) - (Mc - ΔM/2))` and requires 30 events; uncertainty is a descriptive standard error. See [Mignan & Woessner's CORSSA review](https://corssa.ethz.ch/export/sites/corssa/.galleries/articles-pdf/Mignan-Woessner-2012-CORSSA-Magnitude-of-completeness.pdf_2063069299.pdf).

## Models

- Historical frequency: per-cell positive-window frequency with a half-count correction.
- Stationary Poisson: per-cell count rate with one regional cell-window equivalent of shrinkage; `P(N≥1)=1-exp(-λT)`. Independence and stationarity are strong approximations.
- Smoothed Poisson: Gaussian spatial smoothing of training rates, preserving total rate.
- Recent-rate mixture: train-fitted convex combination of historical rate and recent 7/30-day counts. It is a simplified activity reference, **not ETAS**.
- Modified Omori: maximum likelihood for `n(t)=K/(t+c)^p` over a bounded candidate sequence, requiring 20 events. A 150 km / 90-day association heuristic is not causal event attribution. No parameter-uncertainty claim, secondary triggering or out-of-sequence validation. [Utsu, Ogata & Matsu'ura (1995)](https://www.jstage.jst.go.jp/article/jpe1952/43/1/43_1_1/_article), DOI 10.4294/jpe1952.43.1.
- Actual supervised candidates: standardized Logistic Regression, Random Forest, histogram gradient boosting classification and Poisson count boosting. No random split of forecast windows.
- Actual neural candidates: small GRU, LSTM and TCN on eight past aggregate feature windows. Causal left padding for TCN; no future observations supplied. A compact masked Transformer is implemented and shape/serialization tested, but not trained by default. Autoencoder is deferred.

Full ETAS requires a likelihood-based background and marked temporal/spatial triggering model, including secondary triggering in the forecast window. This has not been implemented. [Ogata (1988)](https://bemlar.ism.ac.jp/zhuang/Refs/Refs/ogata1988.pdf), DOI 10.1080/01621459.1988.10478560, is a reference for future work, not an implementation claim.

## Evaluation

Chronological windows: first 60% train, next 10% calibration/early stopping, next 10% selection, last 20% final test. Every split purges training labels ending after the following segment begins. Preprocessing fits only training data. Platt calibration uses the calibration segment; final testing never sets weights or parameters.

Neural early stopping and learning-rate scheduling monitor the calibration segment, so calibration/early-stop reuse is another limitation. Ensemble weights minimize selection-period log loss with nonnegative weights summing to one. Selection requires ≥2% relative Brier improvement, a positive moving-time-block interval, and no log-loss deterioration versus stationary Poisson. This same selection data also estimates weights; it is not an independent significance test and can be optimistic. Final holdout results are descriptive and multiple candidate comparisons are not multiplicity-corrected.

The API field `pr_auc` uses scikit-learn average precision (step-weighted AP), rather than trapezoidal integration of the precision-recall curve. Report Brier, Brier skill, log loss, PR AP, secondary ROC AUC, precision/recall at 0.5, false-positive/missed-event rates, reliability bins, count MAE, mean Poisson log likelihood and information gain. Classifier count means are implied distributional approximations, not calibrated count distributions. Four-window moving-block bootstrap uses 400 resamples, keeping all spatial cells together; long-range dependence may exceed the chosen block length.

Three expanding-origin Logistic Regression checks are separate from final holdout tuning. Official pyCSEP tests are not implemented; custom metrics do not constitute CSEP certification. See the [official pyCSEP documentation](https://docs.cseptesting.org/).

## Prospective testing

Issued forecasts are append-only and checksummed. Their issuance/cutoff/expiry, model version, region, cells, threshold and outputs are fixed. Evaluation waits two days after expiration and stores results separately. Initial archives have not yet expired. Overlapping daily issues of seven-day forecasts must not be counted as independent samples. The UI displays insufficient prospective evidence.

## V2 corrections and experiments
These corrections supersede the original implementation's boundary/calibration behavior. Partition labels now require `label_end + reporting_delay <= next_partition_issue`, rather than only nonoverlapping labels. Neural early stopping uses an internal training segment; external calibration remains separate. New classifier outputs derive their explicitly assumed Poisson means from calibrated probabilities; ensembles mix member count distributions. Historical frequency means are constrained to be at least the occurrence probability. Old immutable forecasts/results are preserved.

The regional ETAS intensity is background plus magnitude-dependent offspring productivity times normalized temporal and spatial densities. The Omori kernel is truncated at 365 days and integrates to one over its support. Spatial triggering is an isotropic Gaussian in Lambert cylindrical equal-area kilometers; finite-rectangle Gaussian mass enters the likelihood integral. Background cell density is fixed from training. The GR-dependent productivity parameterization constrains the theoretical unbounded branching mean below one; magnitudes are independently truncated at M9.5. Simulation propagates all offspring generations, including the reporting-lag bridge, then counts events in the actual forecast window. Cell probabilities and region probabilities are frequencies from common simulated catalogs, never sums of cell probabilities. Parameter/catalog uncertainty is not captured by these conditional catalogs. This restricted ETAS variant differs from more comprehensive, anisotropic or completeness-aware implementations. [Ogata (1998)](https://doi.org/10.1023/A:1003403601725).

New scientific candidates: shared-dispersion NB2 fitted on natural training counts; regularized Poisson residual correction with stationary-rate offset; eight added past-only summaries (3/14-day counts, inter-event CV, missing-depth fraction, MAXC/missingness flags and depth spread). Feature ablation compares identical RF configurations. Additional features did not improve the inspected test result. The original recurrent point process uses a GRU conditional rate, exponential inter-event hazard, categorical cell density and independent GR marks; it is an actual event-process likelihood experiment, not a classifier labeled as a point process.

The [EarthquakeNPP benchmark](https://arxiv.org/abs/2410.08226) supplies a stronger scientific comparison; its published results did not establish neural superiority over ETAS. Our smaller California protocol probe differs from the authors' experiments and is explicitly not a reproduction. All V2 comparisons reuse an already examined historical test interval and are exploratory. No new candidate is automatically promoted. Prospective verification now preserves catalog revisions separately and aggregates only disjoint, identical-configuration windows; minimum sample gates are not evidence of skill.


## Geographic interpretation and observational summaries

Overview compares counts against a separate preceding 364-day catalog rate in identical geographic bounds. Worldwide summaries use a matched M4.5+ floor to avoid comparing the recent M2.5+ download selection against historical M4.5+ acquisition. It is descriptive, not a significance test, precursor or forecast. Current catalog revisions and completeness limitations remain visible.

Fault distance is the minimum WGS84 ellipsoid surface distance from a coordinate to the piecewise geodesic mapped trace. A conservative triangle-inequality bound prunes segments; bounded minimization checks interior and both endpoints (0.01 m numerical tolerance does not imply mapping accuracy). Segment length is summed WGS84 geometry, never predicted rupture length. Surface proximity does not attribute an earthquake to a fault or estimate ground shaking.

Proximity bands buffer 2 km-sampled geodesic traces in a locally centered ellipsoidal azimuthal-equidistant plane, using round polygon approximations, then transform back to geographic coordinates. These are approximate distance visualizations; distortion and polygon approximation increase with extent. They are not official hazard zones or safety thresholds. No geological feature was added to forecasting inputs without a controlled experiment. PB2002 boundaries stay distinct from crustal fault traces; unreported subduction classifications are not inferred.

## Global monitoring and prospective separation
Country/quality/global-map analyses use actual bounded acquired observations, explicit thresholds/geometries and source limits. Training stays regional. MAXC, station counts and local first-seen timestamps do not establish completeness, agency publication delay or physical precursors. Country land counts exclude offshore regions and cannot rank safety.

The preregistered competition freezes the corrected comparison artifacts/configuration and code hashes, using one seven-day issuance every seven days, all 24 cells together, origin-time lag one day and advance archival. Data snapshots contain only acquired observations before archive and origins before cutoff. ETAS/NPP simulate the lag plus target window and summarize the target only; joint regional probabilities use simulated catalogs. Bernoulli cell probabilities are never added. Verifications wait seven days past expiry, preserve catalog versions and score identical outcomes with Brier/log loss/calibration/count diagnostics. Moving four-issuance blocks preserve spatial dependence; early intervals are descriptive. Prospective results, fresh independent sequence tests and multiplicity-adjusted reviews are still required; no automatic promotion.

The worldwide Omori workspace is a conditional single-parent temporal fit over heuristic 150km candidate sequences, not global ETAS validation. Garwood intervals condition on fitted c/p; Poisson predictive intervals exclude parameter/membership/catalog error. Older first-90-day extrapolations are historical. Underground coordinates use actual WGS84 geodesic distance and source depths, with explicit axis aspect; no fault/slab inference.

Competition verification also has an append-only, pre-outcome acquisition eligibility guard. A completed matching regional USGS job must be less than 15 minutes old, cover the original forecast geography/magnitude/time scope, and have committed its processed export. Stale/missing/wrong-scope data defers scoring rather than becoming false zero-event outcomes. This gate neither reconstructs historical publication nor certifies completeness. It does not alter the frozen predictions, metrics or protocol. The first competition window expires December 5, 2026; its seven-day allowance makes December 12 the earliest verification date. Original legacy forecast evaluation retains its separately documented two-day allowance.

### Mapped-trace presence versus source models

Country fault support counts use original GEM fault/unclassified trace intersections with generalized Natural Earth land geometry. An empty intersection is missing acquired coverage, not proof of no faults, no seismic hazard or site safety. Counts exclude offshore geography and some small islands, and alternative interpretations can overlap. Presence is not completeness. INGV EFSM20 crustal-source top edges are horizontal projections from a continental scientific model; they may be buried. They remain separately styled/attributed context and do not enter surface-trace distance/bands or forecasting. Original source parameters are preserved; maximum modeled magnitude describes source-capacity assumptions, not a future-event magnitude. See DATA_SOURCES.md for verified references/licensing and acquisition limitations.

## Next-generation reproducibility and aftershock development protocol

`scripts/audit_nextgen.py` reloads the saved calibrated RF and reproduces all2,736 held-out predictions at absolute1e-12, checks chronological label-availability purges and recomputes all11 saved model metrics using the original1e-7 scoring clamp. The GRU float32/Parquet metric discrepancy (~1.7e-9 in log loss) is explicitly reported with1e-8 tolerance; other score comparisons use1e-12. This replays an already inspected exploratory test, not fresh evidence.

The separate frozen restricted-ETAS development benchmark selects time-ordered M6.5+ main events during2023-08-11 through2024-08-24 with eight-day separation, without outcome-based selection. Five cases meet the configuration. Issue time is origin+1day+1second; inputs stop at issuance−1day. Labels are later events only. At each issue,64 recursively triggered seven-day catalogs generate coherent nested1/3/7-day M4.5+ counts inside100km, clipped to the original Philippine research bounds. WGS84 geodesic distances select radius membership. A Gamma-Poisson background predictive distribution uses365days strictly before main-event origin with Jeffreys shape count+0.5.

ETAS specification and raw catalog hashes plus benchmark code identity are frozen in each checkpoint protocol; completed matching sequences resume. Final test period is not used; no refitting or promotion. Wilson95% intervals express finite simulation error only. Empirical discrete count quantiles and Gamma-Poisson predictive count intervals do not establish ETAS parameter/model uncertainty. Horizons overlap within a sequence and are scored separately. Five sequences cannot establish general skill. RF marginal cell probabilities lack a validated joint radius contract and are not summed into an invalid comparison.

Local acquisition times and preferred catalog revisions cannot reconstruct historical publication times; a one-day delay is only a sensitivity assumption. Immediate post-mainshock magnitude completeness, depth/regime suitability and boundary effects remain unresolved. The benchmark includes a very deep M7.1 event rather than selectively excluding an unfavorable case after observing results.

Historical Explorer playback reveals loaded observations only. It does not represent as-of model training or scientific forecasting examination. USGS event-product snapshots are observed scientific context, never predictors from future product revisions.

## Street-location context (no new forecasting model)

The displayed photograph's provider coordinates define the scientific query; the user's initial search coordinate and their exact WGS84 offset are separately disclosed. Query radius, origin-time interval and minimum magnitude remain explicit. Indexed conservative bounding boxes (date-line/polar aware) precede exact WGS84 surface-distance filtering; maximum10,000 candidates/100 displayed events is disclosed. Distance is epicentral, not hypocentral or shaking. Recent/prior30-day comparisons are descriptive and gated by reference span/truncation; reporting changes and magnitude differences can confound them.

Fault distance uses the nearest point on actual acquired mapped line segments, independently for GEMglobal/PH116 inventories; EFSM20 modeled edges never become surface proximity. PB2002 context is a dated reference model, not a measured local fault association. Missing inventory/features are unknown, not geographic safety. Geographic radius outlines are not hazard zones.

Street forecasts reuse only a hash-verified unexpired archived regional cell and clearly identify its original whole bounds/threshold/horizon/cutoff/version. No building/street occurrence probability, new spatial downscaling, arbitrary cell sum, model fit or validation transfer is performed. No shaking/hazard/soil/Vs30, damage or structural safety is inferred from photographs. Panoramax view rotation is relative and uncalibrated; geodesic bearings in the overhead view remain scientific coordinates. Provider images/capture metadata are not inputs to the corrected RF, ETAS or any research model.

## Coordinated developer review

Task completion now requires independent recorded software review; forecasting/scientific tasks also require Seismo review and user approval before public model promotion. The local ledger and office are workflow tools, not new scientific evidence. No forecasting definition, data split, model, calibration, competition inference or issued forecast was changed. Service-verification recovery hashes protect evidence identities; software checkpoint tests do not establish earthquake forecasting skill.
