# Executed experiments

Run **20261126T140435-189f16**, seed 42. Actual USGS data, not synthetic benchmark records. Features: 13,632 cell-windows / 568 issuance windows. Configuration: M4.5+, 3° cells, 7 days, one-day reporting lag. Feature warm-up starts 2015; first issuance is 2016-01-01.

| Segment | First issue | Last issue | Samples | Positive samples |
|---|---|---|---:|---:|
| training | 2016-01-01 | 2022-07-01 | 8,160 | 1,139 |
| calibration | 2022-07-08 | 2023-08-04 | 1,368 | 228 |
| selection | 2023-08-11 | 2024-09-06 | 1,368 | 217 |
| test | 2024-09-13 | 2026-11-13 | 2,736 | 425 |

The final test has 2,736 cell-windows and 425 positive cell-windows; positive cells are not the same as the number of individual earthquakes. Training, calibration, selection and testing use distinct chronological segments. Targets at split boundaries are purged.

| Model | Brier ↓ | Skill vs Poisson | Log loss ↓ | PR AUC ↑ |
|---|---:|---:|---:|---:|
| historical_frequency | 0.08665 | 2.83% | 0.27072 | 0.59046 |
| stationary_poisson | 0.08917 | 0.00% | 0.27676 | 0.58666 |
| smoothed_poisson | 0.09252 | -3.76% | 0.30723 | 0.56175 |
| recent_rate_mixture | 0.08538 | 4.25% | 0.26742 | 0.63622 |
| logistic_regression | 0.08615 | 3.39% | 0.28793 | 0.61658 |
| random_forest | 0.08240 | 7.59% | 0.26274 | 0.64651 |
| hist_gradient_boosting | 0.08433 | 5.43% | 0.26724 | 0.63064 |
| poisson_boosting | 0.08496 | 4.73% | 0.27063 | 0.62270 |
| gru | 0.08483 | 4.87% | 0.26981 | 0.62839 |
| lstm | 0.08542 | 4.20% | 0.27090 | 0.61893 |
| tcn | 0.08452 | 5.22% | 0.26851 | 0.62764 |
| validation_ensemble | 0.08253 | 7.44% | 0.26153 | 0.64329 |

**Measured improvement:** Random Forest improves Brier score by 7.59% versus stationary Poisson. The validation-selected ensemble improves by 7.44%. Random Forest's improvement versus the stronger recent-rate mixture is 0.00298 Brier units, with a descriptive 95% moving-block interval [0.00054, 0.00571]. The ensemble's corresponding interval is [0.00156, 0.00429]. These retrospective comparisons are exploratory; they do not establish prospective skill or universal superiority.

**Neural result:** GRU/LSTM/TCN have lower point-estimate Brier errors than stationary Poisson, but their block intervals cross zero. Their intervals versus the recent-rate mixture also cross zero. No reliable neural advantage was demonstrated. The ensemble was selected on validation data; Random Forest was slightly better on final-test Brier, and the selection was not changed using that test result.

| Model | Training seconds | Epochs | Parameters |
|---|---:|---:|---:|
| logistic_regression | 0.088 | — | — |
| random_forest | 0.234 | — | — |
| hist_gradient_boosting | 0.132 | — | — |
| poisson_boosting | 0.124 | — | — |
| gru | 3.890 | 12 | 1601 |
| lstm | 1.086 | 12 | 2129 |
| tcn | 1.059 | 11 | 1537 |

Total observed training/evaluation wall time: 8.023 seconds. Ending process RSS: 611.1 MiB, **not peak memory**. CPU-only. Calibration and bootstrap computation are included in total time; feature generation/download time is separate. GRU/LSTM/TCN checkpoints and optimizer states were saved; automated resume is incomplete.

Ensemble weights learned from selection log loss:

```json
{
  "historical_frequency": 0.2336182934618529,
  "stationary_poisson": 0.2104870537270979,
  "smoothed_poisson": 2.8189256484623115e-18,
  "recent_rate_mixture": 0.24353758305724668,
  "logistic_regression": 0.1309457487168362,
  "random_forest": 2.0383000842727483e-17,
  "hist_gradient_boosting": 0.0,
  "poisson_boosting": 1.474514954580286e-17,
  "gru": 1.1709383462843448e-17,
  "lstm": 7.768308565858639e-17,
  "tcn": 0.18141132103696617
}
```

Frozen-model delay sensitivity (same test labels, no refitting):

| Assumed reporting delay | Brier |
|---|---:|
| 0 days | 0.08279 |
| 1 days | 0.08253 |
| 3 days | 0.08307 |
| 7 days | 0.08331 |

This sensitivity cannot recover historical publication times or revised solutions. The exact input snapshot was reconstructed from preserved source records and its hash matched the original feature metadata. It is retained beside the model artifacts as catalog-snapshot.parquet. Current live catalog revisions do not rewrite the frozen experiment.

Three expanding-origin checks are in artifacts/reports/walk-forward.json. Detailed reliability points, confusion-derived metrics, count errors, information gain and paired baseline comparisons are in artifacts/reports/latest-training.json. Official pyCSEP tests and independent prospective evaluations are incomplete. Forecasts issued on 2026-11-26 have not yet expired; prospective skill is insufficient evidence.

## V2 benchmark resource probe
The first EarthquakeNPP ComCat probe (1995–1998 training) completed neural training but the ETAS likelihood exceeded its declared 4,000,000 parent-pair budget. No forecast or comparison was emitted. Log: artifacts/reports/v2-benchmark-pair-budget-failure.log. Retrying with a declared one-year 1997–1998 fit for both models; this is a protocol smoke experiment, not reproduction of published scores.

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


### Geological/UX verification (not a forecasting experiment)
No model fitting or re-evaluation was necessary. Active `20261126T140435-189f16` bundle SHA-256 remains `b421df68f8db6ec3c9e58c1734028fd62672a6dec5cb600c1a5d8229f22e6ed0`. New deterministic geodesic tests cover interior minima, endpoints and the date line; an isolated summary fixture checks reference-window separation. Rendering exposed overlapping GEM constituent traces; source selection was corrected to the dedicated Philippines constituent. Geometry acquisition and interface tests do not demonstrate predictive improvement.

## Prospective Global-upgrade milestone — 2026-11-27
No completed experiment was retrained or tuned. Prior negative comparisons remain unchanged. Registered frozen protocol `534e6991191ea40b041a600d1b7797ff62d1c92d479bc14f2403becf06e94dd5`; actual issue `ebe20ebf8dd34daa934ea78121a0685b` archived before 2026-11-28 00:00UTC, expires 2026-12-05 00:00UTC, 11 models ×24 cells, M4.5+, seven days. Candidate code/model hashes, acquired data cutoff/hash/snapshot and every cell's count/probability are saved. 128 conditional catalogs for each generative member include secondary triggering and the reporting-delay gap. Verification waits seven additional days. **No observed outcomes or improvement result exists yet.** This is a local preregistered competition, not an official CSEP testing-center experiment. Omori global fits are unvalidated conditional sequence descriptions and are not counted as demonstrated forecasting improvements.

Before the first validity period, archived an additional application-level acquisition gate in artifacts/competition/quality-gate.json: successful matching regional synchronization within 15 minutes and a committed processed export are required before scoring. Original protocol/predictions/metric implementation remain unchanged. Executed `competition-evaluate` after final rebuild: `evaluated=[]`, `status=insufficient_evidence`, as expected before expiry. No candidate promotion, additional tuning or new training. All 19 original model/experiment hashes match the protected snapshot.

### Fault-source coverage audit — 27 November 2026

This is a geographic source-presence audit, not a forecasting experiment. Full-resolution GEM default trace intersections with 177 generalized country land polygons: 106 have records, 71 do not; no national completeness established. Optional INGV EFSM20 top-edge source models were acquired and checked separately (1,248 total; Iceland eight land intersections versus zero GEM). Original geometry/parameters and checksums retained. No model was retrained, tuned or promoted and no forecast score changed; all 19 protected model/experiment file hashes remain preserved. Scientific sources, unsuccessful additional-source retrievals and limitations are in DATA_SOURCES.md and docs/FAULT_COVERAGE.md.

## Frozen aftershock development benchmark — actual run, 28 November 2026 local

Command: `.venv/bin/python scripts/run_aftershock_benchmark.py --repeats 64 --max-sequences 6`. No training/refit/promotion. Five selected development events:us6000lp12,us7000lff4,us6000m2jp,us7000myfa,us6000nhqc. Four are52/40/62.574/32km depth; us7000myfa is639.503km deep, highlighting a limitation of the restricted depth-independent model. Parameters predate all cases; final test not used.

|Horizon|Sequences|ETAS Brier|Background Brier|ETAS log loss|Background log loss|ETAS count MAE|Background count MAE|
|---|---:|---:|---:|---:|---:|---:|---:|
|1day|5|0.191357421875|0.181186580839|0.570425204172|0.580961151570|13.759375|13.699452|
|3days|5|0.172851562500|0.407411072489|0.527127916567|1.054040470044|24.168750|24.963562|
|7days|5|0.174609375000|0.246503396158|0.554204451644|0.622602647405|31.956250|34.381644|

ETAS empirical95% count interval coverage was0.8 at each horizon; background0.8/0.8/0.4. These five-case fractions are not reliable coverage validation. Scores are mixed; the observed count errors are an important negative finding. No confidence-of-improvement claim, RF radius comparison or promotion. Probability simulation intervals do not capture parameter uncertainty. Horizons within each sequence overlap and are not pooled as independent evidence.

Initial execution recorded **0.683132seconds**, per-case~0.10–0.16seconds, final process RSS238MiB; resource snapshots are not peaks. Rerun reused allfive completed identity-matched checkpoints (0.000423seconds recorded resume work). First-run report retained at `artifacts/reports/nextgen-aftershock-first-run.json`; current protocol/cases/report under `artifacts/research/aftershock-dev-*`, checksum pointer `aftershock-benchmark-latest.json`. Timing excludes the initial catalog/module load as documented by code scope. Synthetic safety tests remain isolated under tests/.

Reference audit command `.venv/bin/python scripts/audit_nextgen.py` reproduced2,736 RF predictions, Brier0.08268709481003933 and all11 candidate saved metrics. Original clamp and float32 rounding differences were diagnosed and explicitly recorded, not edited out of scientific artifacts. Report `artifacts/reports/nextgen-reference-audit.json`. Neither reproduction nor five development sequences create fresh independent forecasting evidence.

## Street Explorer engineering verification (not a predictive experiment)

Added free imagery adapters/local scientific profiles without training or re-evaluating candidates against the held-out test. No new forecasting skill/promotion claim. Corrected RF/reference, all19 protected model/experiment hashes and four issued forecasts preserved by the read-only global audit. Six actual bounded imagery point probes and source-declared360 photo delivery are recorded in data/manifests/street-services-verification.json; these measure service functionality/partial availability, not earthquake performance. New synthetic fixtures stay in isolated tests. Browser failures and corrected runs are retained in PROGRESS.md; no fictional photographs or probabilities used as live verification.

## Agent Office engineering milestone

Genuine native Codex specialist delegation is visible in the official local office. Nexus hardened source/query/provider-matched verification recovery with offline synthetic fixtures; Sentinel independently reviews the implementation and task ledger. Actual software test counts and failures are recorded in PROGRESS.md, not interpreted as model experiments or new held-out/prospective forecasting evidence. No public refresh, candidate fitting or changed forecast result.

## Atlas sprint reference audit — 28 November 2026

Neural reran the two-thread saved-inference audit: all2,736 RF probabilities and11 stored metric comparisons reproduce; corrected RF Brier remains0.08268709481003933. Original artifact hashes are unchanged. `docs/agent-office/reviews/ML-002.md` records measured training-only completeness-proxy missingness and candidate information/objective differences; these suggest hypotheses, not causal explanations or new skill. Its RF feature-group ablation is a proposed development protocol, not an executed experiment. No refit, new candidate, test reuse for tuning, new issue or promotion occurred. Ordinary scheduler training has been removed; model research requires a separate scoped review and resource gate.

Seismo source review identified a further limitation of the frozen five-sequence aftershock benchmark: history ends at mainshock origin+1second, while simulation begins at origin+one day+1second, omitting latent triggering during that reporting gap. Existing scores/checkpoints remain unchanged and exploratory. A corrected gap-aware development experiment requires a new protocol/source identity; do not resume old checkpoints as corrected evidence. Frozen competition independently simulates gap plus target and is unchanged. See `docs/agent-office/reviews/SCI-002.md`.

Final engineering acceptance:242container Python and39real rendered checks passed, alongside lint/production builds. These are software verification results, not a new predictive experiment or forecasting-skill result. Final protected integrity preserves the19model/experiment identities and four issued payloads; worker restoration awaits the RAM gate (OPS-004).
