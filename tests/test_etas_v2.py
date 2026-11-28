import copy

import numpy as np
import pandas as pd
import pytest
from scipy.integrate import quad

from seismoai.etas import (
    MEMORY_DAYS,
    fit,
    project,
    simulate,
    spatial_mass,
    summarize,
    temporal_cdf,
    temporal_density,
    temporal_inverse,
    unproject,
)
from seismoai.features import snapshot, split_samples


def test_normalized_omori_and_inverse():
    for c, p in [(0.01, 1.1), (0.5, 1.8)]:
        assert quad(lambda x: temporal_density(x, c, p), 0, MEMORY_DAYS)[0] == pytest.approx(1)
        u = np.linspace(0, 1, 100)
        np.testing.assert_allclose(temporal_cdf(temporal_inverse(u, c, p), c, p), u, atol=1e-10)
    assert temporal_cdf(-1, 0.1, 1.2) == 0
    assert temporal_cdf(1000, 0.1, 1.2) == 1


def test_projection_and_spatial_integral():
    coordinates = np.array([[116, 4], [128, 22], [125.6, 7.1]])
    xy = project(coordinates[:, 0], coordinates[:, 1], 13)
    np.testing.assert_allclose(unproject(xy, 13), coordinates)
    assert spatial_mass(np.array([[0, 0]]), [[-1000, -1000], [1000, 1000]], 10)[0] == 1
    assert spatial_mass(np.array([[0, 0]]), [[0, 0], [1000, 1000]], 10)[0] == pytest.approx(0.25)


def test_label_availability_is_purged(frame, config):
    samples = pd.concat(
        [snapshot(frame, d, config) for d in pd.date_range("2018-06-01", periods=60, freq="7D")]
    )
    parts = split_samples(samples, reporting_delay_days=3)
    for before, after in zip(parts, parts[1:]):
        assert before.label_end.max() + pd.Timedelta(days=3) <= after.issuance.min()


@pytest.fixture
def fitted(frame, config):
    return fit(frame, config, "2018-02-01", "2018-08-01", maxiter=3)


def test_fit_rejects_future_information(frame, config, fitted):
    import json

    json.dumps(fitted, allow_nan=False)
    changed = frame.copy()
    changed.loc[changed.time >= "2018-08-01", "magnitude"] = 9
    second = fit(changed, config, "2018-02-01", "2018-08-01", maxiter=3)
    assert second["parameters"] == fitted["parameters"]
    assert 0 < fitted["parameters"]["branching"] < 1


def test_catalogs_reproducible_nested_and_budgeted(frame, config, fitted):
    a = simulate(fitted, frame, "2018-09-01", 30, repeats=12, seed=42)
    b = simulate(fitted, frame, "2018-09-01", 30, repeats=12, seed=42)
    for x, y in zip(a, b):
        np.testing.assert_array_equal(x, y)
        assert ((x[:, 0] >= 0) & (x[:, 0] < 30)).all()
    short = summarize(a, config, horizon_days=7)
    long = summarize(a, config, horizon_days=30)
    large = summarize(a, config, horizon_days=30, threshold=5)
    assert (short["probability"] <= long["probability"]).all()
    assert (large["probability"] <= long["probability"]).all()
    assert long["regional_probability"] >= long["probability"].max()
    explosive = copy.deepcopy(fitted)
    explosive["parameters"]["mu"] = 1000
    with pytest.raises(ValueError, match="budget"):
        simulate(explosive, frame, "2018-09-01", 30, repeats=2, max_events=3)


def test_pair_budget_rejects_instead_of_dropping_data(frame, config):
    with pytest.raises(ValueError, match="pair budget"):
        fit(frame, config, "2018-02-01", "2018-08-01", max_pairs=5)
