import numpy as np
from scipy.stats import poisson
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    log_loss,
    mean_absolute_error,
    precision_score,
    recall_score,
    roc_auc_score,
)

from .science import count_log_likelihood


def metrics(y, probability, counts=None, expected=None, baseline_brier=None):
    y = np.asarray(y, dtype=int)
    p = np.clip(np.asarray(probability, dtype=float), 1e-7, 1 - 1e-7)
    if len(p) != len(y) or not np.isfinite(p).all():
        raise ValueError("Invalid prediction shape or nonfinite probabilities")
    predicted = p >= 0.5
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    observed, forecast = calibration_curve(y, p, n_bins=8, strategy="quantile")
    brier = float(brier_score_loss(y, p))
    result = dict(
        n=len(y),
        positives=int(y.sum()),
        prevalence=float(y.mean()),
        brier=brier,
        log_loss=float(log_loss(y, p, labels=[0, 1])),
        pr_auc=float(average_precision_score(y, p)) if y.sum() else None,
        roc_auc=float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else None,
        precision=float(precision_score(y, predicted, zero_division=0)),
        recall=float(recall_score(y, predicted, zero_division=0)),
        false_positive_rate=float(fp / (fp + tn)) if fp + tn else None,
        missed_event_rate=float(fn / (fn + tp)) if fn + tp else None,
        reliability=[{"forecast": float(a), "observed": float(b)} for a, b in zip(forecast, observed)],
        decision_threshold=0.5,
    )
    result["false_alarm_ratio"] = float(fp / (fp + tp)) if fp + tp else None
    bins = np.digitize(p, np.linspace(0, 1, 11), right=True)
    result["expected_calibration_error"] = float(
        sum(
            np.mean(bins == index) * abs(float(y[bins == index].mean()) - float(p[bins == index].mean()))
            for index in range(1, 11)
            if np.any(bins == index)
        )
    )
    if baseline_brier is not None:
        result["brier_skill"] = 1 - brier / baseline_brier if baseline_brier > 0 else None
    if counts is not None and expected is not None:
        result["count_mae"] = float(mean_absolute_error(counts, expected))
        result["poisson_log_likelihood_per_cell_window"] = count_log_likelihood(counts, expected)
        lower, upper = poisson.ppf(0.025, expected), poisson.ppf(0.975, expected)
        result["count_interval_coverage_95_poisson_assumption"] = float(
            np.mean((np.asarray(counts) >= lower) & (np.asarray(counts) <= upper))
        )
    return result


def paired_block_interval(y, baseline, candidate, issuance, seed=42, repeats=400, block_windows=4):
    """Moving time-block bootstrap retaining all spatial cells together; descriptive, not proof."""
    import pandas as pd

    delta = (np.asarray(y) - np.asarray(baseline)) ** 2 - (np.asarray(y) - np.asarray(candidate)) ** 2
    grouped = pd.DataFrame({"date": issuance, "delta": delta}).groupby("date").delta.mean().values
    if len(grouped) < block_windows * 3:
        return {
            "mean_brier_improvement": float(delta.mean()),
            "ci95": [None, None],
            "time_blocks": len(grouped),
        }
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(repeats):
        starts = rng.integers(
            0, len(grouped) - block_windows + 1, size=int(np.ceil(len(grouped) / block_windows))
        )
        sample = np.concatenate([grouped[i : i + block_windows] for i in starts])[: len(grouped)]
        values.append(sample.mean())
    return {
        "mean_brier_improvement": float(delta.mean()),
        "ci95": np.quantile(values, [0.025, 0.975]).tolist(),
        "time_blocks": len(grouped),
        "block_windows": block_windows,
        "resamples": repeats,
    }
