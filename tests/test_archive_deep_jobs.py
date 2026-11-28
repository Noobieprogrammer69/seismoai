from datetime import datetime, timedelta

import numpy as np
import pytest
import torch
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from seismoai.db import Forecast, digest_json, engine, initialize, session
from seismoai.deep import SequenceNetwork, sequence_arrays
from seismoai.features import FEATURES, snapshot
from seismoai.jobs import exclusive_job


def test_forecast_archive_immutable():
    initialize()
    now = datetime(2020, 1, 1)
    payload = {"probability": 0.2, "cell_id": "synthetic-archive-test"}
    with session() as db:
        db.add(
            Forecast(
                id="test-immutable",
                issued_at=now,
                expires_at=now + timedelta(days=7),
                model_version="synthetic-test",
                payload=payload,
                digest=digest_json(payload),
            )
        )
    for statement in (
        "UPDATE forecasts SET model_version='changed' WHERE id='test-immutable'",
        "DELETE FROM forecasts WHERE id='test-immutable'",
    ):
        with pytest.raises(DatabaseError, match="immutable"):
            with engine.begin() as connection:
                connection.execute(text(statement))


def test_digest_stability():
    assert digest_json({"a": 1, "b": 2}) == digest_json({"b": 2, "a": 1})
    with pytest.raises(ValueError):
        digest_json({"probability": float("nan")})


@pytest.mark.parametrize("kind", ["gru", "lstm", "tcn", "transformer"])
def test_sequence_shapes_causality_and_checkpoint(kind, tmp_path):
    torch.manual_seed(42)
    torch.set_num_threads(1)
    network = SequenceNetwork(len(FEATURES), 8, kind)
    network.eval()
    values = torch.randn(4, 8, len(FEATURES))
    with torch.no_grad():
        prediction = network(values)
    assert prediction.shape == (4,)
    assert torch.isfinite(prediction).all()
    path = tmp_path / f"{kind}.pt"
    torch.save(network.state_dict(), path)
    second = SequenceNetwork(len(FEATURES), 8, kind)
    second.load_state_dict(torch.load(path, weights_only=True))
    second.eval()
    with torch.no_grad():
        torch.testing.assert_close(prediction, second(values))


def test_sequence_windows_do_not_see_later_features(frame, config):
    import pandas as pd
    from sklearn.preprocessing import StandardScaler

    samples = pd.concat(
        [snapshot(frame, d, config) for d in pd.date_range("2019-01-01", periods=12, freq="7D")],
        ignore_index=True,
    )
    scaler = StandardScaler().fit(samples[FEATURES])
    x = sequence_arrays(samples, scaler, 4)
    changed = samples.copy()
    changed.loc[changed.issuance > samples.issuance.iloc[8], FEATURES] = 100000
    y = sequence_arrays(changed, scaler, 4)
    np.testing.assert_array_equal(x[:12], y[:12])


def test_only_one_expensive_job():
    with exclusive_job():
        with pytest.raises(ValueError, match="Another expensive job"):
            with exclusive_job():
                pytest.fail("Lock incorrectly allowed two workers")


def test_optional_station_parser():
    from seismoai.waveform import station_text_to_geojson

    result = station_text_to_geojson("# header\nXX|TEST|7|125|1|SYNTHETIC ONLY|2020-01-01|\n")
    assert result["features"][0]["geometry"]["coordinates"] == [125, 7]
    assert result["features"][0]["properties"]["network"] == "XX"


def test_waveform_budget_before_optional_import():
    from seismoai.waveform import download_waveform

    with pytest.raises(ValueError, match="Waveform budget"):
        download_waveform("XX", "TEST", "", "BHZ", "2020-01-01T00:00:00", "2020-01-02T00:00:00")
