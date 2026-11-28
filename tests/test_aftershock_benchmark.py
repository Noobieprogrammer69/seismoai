"""Synthetic fixtures prove the new benchmark's temporal/joint-count contracts."""

import json

import numpy as np
import pandas as pd
import pytest

from seismoai import aftershock_benchmark as bench


def test_joint_catalog_counts_are_half_open_and_coherent():
    catalogs = [np.array([[-1, 0, 0, 5], [0.5, 0, 0, 5], [1, 0, 0, 5], [2, 30, 30, 6]]), np.empty((0, 4))]
    one = bench.counts_within(catalogs, [0, 0], 100, 1, 4.5)
    three = bench.counts_within(catalogs, [0, 0], 100, 3, 4.5)
    assert one.tolist() == [1, 0] and three.tolist() == [2, 0]
    assert (one <= three).all()
    assert bench.counts_within(catalogs, [0, 0], 100, 3, 5.5).tolist() == [0, 0]


def test_simulation_interval_does_not_confuse_zero_runs_with_certainty():
    low, high = bench.probability_interval(0, 64)
    assert low == pytest.approx(0, abs=1e-12) and 0 < high < 0.1
    low, high = bench.probability_interval(64, 64)
    assert 0.9 < low < 1 and high == pytest.approx(1)


def test_development_benchmark_never_passes_future_labels_to_simulation_and_resumes(tmp_path, monkeypatch):
    source = tmp_path / "artifacts/research/v2-20261126T101650-9d6f32"
    source.mkdir(parents=True)
    model = {"end": "2022-01-01", "config": {"bounds": [116, 4, 128, 22], "threshold": 4.5}}
    (source / "etas.json").write_text(json.dumps(model))
    frame = pd.DataFrame(
        {
            "id": ["synthetic-background", "synthetic-main", "synthetic-future-label"],
            "time": pd.to_datetime(
                ["2023-10-01", "2023-11-17T08:00:00", "2023-11-19T10:00:00"], format="mixed"
            ),
            "latitude": [8, 8, 8],
            "longitude": [125, 125, 125],
            "magnitude": [4.5, 6.7, 5.0],
            "depth": [10, 10, 10],
            "event_type": ["earthquake"] * 3,
        }
    )
    frame.to_parquet(source / "catalog-snapshot.parquet", index=False)
    monkeypatch.setattr(bench, "ROOT", tmp_path)
    monkeypatch.setattr(bench, "check", lambda: {"test_only": True})
    calls = []

    def simulate(spec, history, issuance, horizon, **kwargs):
        assert history.time.max() < issuance - pd.Timedelta(days=1)
        assert "synthetic-future-label" not in set(history.id)
        calls.append(issuance)
        return [np.empty((0, 4)) for _ in range(kwargs["repeats"])]

    monkeypatch.setattr(bench.etas, "simulate", simulate)
    result = bench.run(32, 6)
    assert not result["retrained"] and not result["promoted"]
    assert not result["protocol"]["final_test_period_used"]
    assert result["sequences"][0]["horizons"][2]["observed_count"] == 1
    resumed = bench.run(32, 6)
    assert len(calls) == 1 and result["sequences"] == resumed["sequences"]
