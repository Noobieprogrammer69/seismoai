import numpy as np
import pandas as pd
import pytest

from seismoai.evaluation import metrics, paired_block_interval
from seismoai.features import FEATURES, cells, snapshot, split_samples
from seismoai.science import (
    b_value,
    completeness,
    fit_omori,
    haversine,
    occurrence_probability,
    omori_integral,
    rate_interval,
)
from seismoai.training import PlattCalibrator, baseline_fit, baseline_predict


def test_geodesic():
    assert haversine(7, 125, 7, 125) == 0
    assert haversine(0, 0, 0, 1) == pytest.approx(111.195, rel=1e-4)


def test_grid_partition(config):
    grid = cells(config)
    assert len(grid) == 4
    assert len({c["id"] for c in grid}) == len(grid)
    assert sum((c["bounds"][2] - c["bounds"][0]) * (c["bounds"][3] - c["bounds"][1]) for c in grid) == 36


def test_poisson_probability_and_coherence():
    assert occurrence_probability(0) == 0
    assert occurrence_probability(1) == pytest.approx(1 - np.exp(-1))
    values = occurrence_probability(np.array([0, 1, 7, 30]))
    assert np.all(np.diff(values) >= 0)
    assert values.max() <= 1
    assert occurrence_probability(0.1) < occurrence_probability(1)


def test_conditional_rate_interval():
    low, high = rate_interval(0, 100, 7)
    assert low == 0 and high > 0
    low, high = rate_interval(100, 100, 7)
    assert low < 7 < high


def test_b_value_and_completeness():
    rng = np.random.default_rng(42)
    magnitudes = 4.5 + rng.exponential(1 / np.log(10), 5000)
    assert b_value(magnitudes, 4.5)["b"] == pytest.approx(1, abs=0.15)
    assert completeness(magnitudes) is not None
    assert b_value([5], 4.5)["b"] is None


def test_omori_integral():
    assert omori_integral(0, 1, 1, 1) == pytest.approx(np.log(2))
    assert omori_integral(1, 2, 0.1, 1.2) > 0
    assert fit_omori([1, 2], 7)["available"] is False
    fit = fit_omori(np.linspace(0.01, 10, 50), 10)
    assert fit["available"] and 0 <= fit["probability"] <= 1


def test_future_events_never_change_inputs(frame, config):
    issue = pd.Timestamp("2019-06-01")
    first = snapshot(frame, issue, config)
    changed = frame.copy()
    changed.loc[changed.time >= issue, "magnitude"] = 9.4
    changed.loc[changed.time >= issue, "depth"] = 700
    second = snapshot(changed, issue, config)
    np.testing.assert_array_equal(first[FEATURES], second[FEATURES])
    assert (first.feature_cutoff < issue).all()


def test_reporting_delay_and_half_open_labels(frame, config):
    issue = pd.Timestamp("2019-06-01")
    extra = frame.iloc[[0]].copy()
    extra["latitude"], extra["longitude"] = 5.0, 123.0
    extra["time"] = issue - pd.Timedelta(hours=6)
    a = snapshot(frame, issue, config)
    b = snapshot(pd.concat([frame, extra]), issue, config)
    np.testing.assert_array_equal(a[FEATURES], b[FEATURES])
    extra["time"] = issue
    c = snapshot(pd.concat([frame, extra]), issue, config)
    assert c["count"].sum() == a["count"].sum() + 1
    extra["time"] = issue + pd.Timedelta(days=7)
    d = snapshot(pd.concat([frame, extra]), issue, config)
    assert d["count"].sum() == a["count"].sum()


def test_purged_chronological_splits(frame, config):
    samples = pd.concat(
        [snapshot(frame, d, config) for d in pd.date_range("2018-06-01", periods=60, freq="7D")],
        ignore_index=True,
    )
    split = split_samples(samples)
    for before, after in zip(split, split[1:]):
        assert before.issuance.max() < after.issuance.min()
        assert before.label_end.max() <= after.issuance.min()


def test_baseline_fit_predict_reload(frame, config, tmp_path):
    import joblib

    samples = pd.concat(
        [snapshot(frame, d, config) for d in pd.date_range("2018-06-01", periods=60, freq="7D")],
        ignore_index=True,
    )
    train, _, _, test = split_samples(samples)
    spec = baseline_fit(train, config)
    predictions = baseline_predict(spec, test, config)
    assert all(np.isfinite(p).all() and np.all((p >= 0) & (p <= 1)) for p, _ in predictions.values())
    path = tmp_path / "baseline.joblib"
    joblib.dump(spec, path)
    np.testing.assert_array_equal(
        predictions["stationary_poisson"][0],
        baseline_predict(joblib.load(path), test, config)["stationary_poisson"][0],
    )


def test_calibration_and_metrics():
    y = np.array([0, 1] * 50)
    p = np.array([0.2, 0.8] * 50)
    calibration = PlattCalibrator().fit(p, y)
    assert ((calibration.predict(p) > 0) & (calibration.predict(p) < 1)).all()
    result = metrics(y, p)
    assert result["brier"] == pytest.approx(0.04)
    assert result["pr_auc"] == 1
    interval = paired_block_interval(y, np.full(100, 0.5), p, np.repeat(np.arange(25), 4))
    assert interval["ci95"][0] > 0


def test_bad_predictions():
    with pytest.raises(ValueError):
        metrics([0, 1], [float("nan"), 0.2])


def test_unknown_depth_does_not_create_nonfinite_features(frame, config):
    frame = frame.copy()
    frame["depth"] = float("nan")
    result = snapshot(frame, pd.Timestamp("2019-06-01"), config)
    assert np.isfinite(result[FEATURES].to_numpy()).all()
    assert (result.mean_depth_30d == 0).all()
