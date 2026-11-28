"""Summarize the initial archived experiment; requires its named models and paired comparisons."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
r = json.loads((ROOT / "artifacts/reports/latest-training.json").read_text())
q = json.loads((ROOT / "artifacts/reports/data-quality.json").read_text())
sensitivity = json.loads((ROOT / "artifacts/reports/reporting-delay-sensitivity.json").read_text())
rows = ["| Model | Brier ↓ | Skill vs Poisson | Log loss ↓ | PR AUC ↑ |", "|---|---:|---:|---:|---:|"]
for name, m in r["test_results"].items():
    rows.append(
        f"| {name} | {m['brier']:.5f} | {m['brier_skill'] * 100:.2f}% | {m['log_loss']:.5f} | {m['pr_auc']:.5f} |"
    )
table = "\n".join(rows)
splits = ["| Segment | First issue | Last issue | Samples | Positive samples |", "|---|---|---|---:|---:|"]
for name, v in r["splits"].items():
    splits.append(
        f"| {name} | {v['start'][:10]} | {v['last_issue'][:10]} | {v['samples']:,} | {v['positive_samples']:,} |"
    )
times = ["| Model | Training seconds | Epochs | Parameters |", "|---|---:|---:|---:|"]
for name, v in r["training"].items():
    times.append(
        f"| {name} | {v['seconds']:.3f} | {v.get('epochs_completed', '—')} | {v.get('parameters', '—')} |"
    )
positive = r["test_results"]["stationary_poisson"]["positives"]
n = r["test_results"]["stationary_poisson"]["n"]
rf = r["test_results"]["random_forest"]
ens = r["test_results"]["validation_ensemble"]
rf_comparison = rf["baseline_comparisons"]["recent_rate_mixture"]
ens_comparison = ens["baseline_comparisons"]["recent_rate_mixture"]
text = f"""# Executed experiments

Run **{r["version"]}**, seed {r["seed"]}. Actual USGS data, not synthetic benchmark records. Features: {r["feature_metadata"]["samples"]:,} cell-windows / {r["feature_metadata"]["windows"]} issuance windows. Configuration: M4.5+, 3° cells, 7 days, one-day reporting lag. Feature warm-up starts 2015; first issuance is 2016-01-01.

{chr(10).join(splits)}

The final test has {n:,} cell-windows and {positive} positive cell-windows; positive cells are not the same as the number of individual earthquakes. Training, calibration, selection and testing use distinct chronological segments. Targets at split boundaries are purged.

{table}

**Measured improvement:** Random Forest improves Brier score by {rf["brier_skill"] * 100:.2f}% versus stationary Poisson. The validation-selected ensemble improves by {ens["brier_skill"] * 100:.2f}%. Random Forest's improvement versus the stronger recent-rate mixture is {rf_comparison["mean_brier_improvement"]:.5f} Brier units, with a descriptive 95% moving-block interval [{rf_comparison["ci95"][0]:.5f}, {rf_comparison["ci95"][1]:.5f}]. The ensemble's corresponding interval is [{ens_comparison["ci95"][0]:.5f}, {ens_comparison["ci95"][1]:.5f}]. These retrospective comparisons are exploratory; they do not establish prospective skill or universal superiority.

**Neural result:** GRU/LSTM/TCN have lower point-estimate Brier errors than stationary Poisson, but their block intervals cross zero. Their intervals versus the recent-rate mixture also cross zero. No reliable neural advantage was demonstrated. The ensemble was selected on validation data; Random Forest was slightly better on final-test Brier, and the selection was not changed using that test result.

{chr(10).join(times)}

Total observed training/evaluation wall time: {r["total_seconds"]:.3f} seconds. Ending process RSS: {r["resident_memory_mb_end"]:.1f} MiB, **not peak memory**. CPU-only. Calibration and bootstrap computation are included in total time; feature generation/download time is separate. GRU/LSTM/TCN checkpoints and optimizer states were saved; automated resume is incomplete.

Ensemble weights learned from selection log loss:

```json
{json.dumps(r["ensemble_weights"], indent=2)}
```

Frozen-model delay sensitivity (same test labels, no refitting):

| Assumed reporting delay | Brier |
|---|---:|
"""
for row in sensitivity["results"]:
    text += f"| {row['reporting_delay_days']} days | {row['metrics']['brier']:.5f} |\n"
text += """
This sensitivity cannot recover historical publication times or revised solutions. The exact input snapshot was reconstructed from preserved source records and its hash matched the original feature metadata. It is retained beside the model artifacts as catalog-snapshot.parquet. Current live catalog revisions do not rewrite the frozen experiment.

Three expanding-origin checks are in artifacts/reports/walk-forward.json. Detailed reliability points, confusion-derived metrics, count errors, information gain and paired baseline comparisons are in artifacts/reports/latest-training.json. Official pyCSEP tests and independent prospective evaluations are incomplete. Forecasts issued on 2026-11-26 have not yet expired; prospective skill is insufficient evidence.
"""
(ROOT / "EXPERIMENTS.md").write_text(text)
card = f"""# Model card

**Model/version:** {r["selected_model"]} / {r["version"]}. Research only. No endorsement by USGS, PHIVOLCS or another agency.

**Intended use:** offline/online exploration of cataloged M4.5+ occurrence per 3° research cell over seven days in the Philippines rectangle. Not suitable for personal evacuation, construction, tsunami, emergency warning, insurance, or safety decisions.

**Training source:** real USGS ComCat; acquired M4+, warm-up 2015 onward, issue windows from 2016. {r["feature_metadata"]["samples"]:,} samples. Current catalog: {q["records"]:,} events spanning {q["coverage"][0]} through {q["coverage"][1]}. Training snapshot contains 29,237 events because four unknown-depth early observations were restored after feature generation; these pre-2015 events do not affect training windows. Original training catalog hash: `{r["feature_metadata"]["dataset_hash"]}`.

**Architecture:** four statistical references, four supervised sklearn candidates, GRU/LSTM/causal TCN, Platt calibration, validation-fitted convex ensemble. Selected ensemble member weights and exact metrics are in EXPERIMENTS.md. The ensemble is a probability combination, not a physical model of fault failure. Expected counts combine distributional approximations and require separate count calibration.

**Evaluation:** chronological train/calibration/selection/final-test segmentation; {n:,} final-test cell-windows, {positive} positive. Selected model Brier {r["test_results"][r["selected_model"]]["brier"]:.5f}, log loss {r["test_results"][r["selected_model"]]["log_loss"]:.5f}. Stationary Poisson Brier {r["test_results"]["stationary_poisson"]["brier"]:.5f}. Results are retrospective, one-region exploratory findings, not externally replicated skill.

**Limitations:** unknown original publication times, preferred-solution revisions, incomplete historical catalog, mixed magnitudes, unverified cell-wise completeness, coarse rectangular grid, class imbalance, limited independent time windows, calibration/early-stop reuse, ensemble selection reuse and multiple comparisons. Neural intervals include no improvement. Full ETAS is absent. No validated outputs for other thresholds/horizons.

**Resources:** CPU-only lightweight profile. Actual training/evaluation {r["total_seconds"]:.3f} s, ending RSS {r["resident_memory_mb_end"]:.1f} MiB. No peak RAM or GPU speed claim.

**Artifacts:** local artifacts/models/{r["version"]}/bundle.joblib, GRU/LSTM/TCN `.pt` checkpoints, report, test predictions and frozen catalog. Binaries and raw data are ignored by Git. The active pointer records a checksum; only trusted local artifacts may be loaded.

**Governance:** versioned training reports, validated baseline fallback, append-only issued forecasts and explicit rollback CLI. Independent prospective evidence, calibration drift checks across versions and full production governance remain incomplete. Public notifications are disabled.
"""
(ROOT / "MODEL_CARD.md").write_text(card)
print("Updated EXPERIMENTS.md and MODEL_CARD.md from actual artifacts")
