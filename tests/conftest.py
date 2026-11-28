"""Synthetic fixtures are test-only and never imported into the research database."""

import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

TEST_ROOT = Path(tempfile.mkdtemp(prefix="seismoai-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_ROOT / 'test.db'}"


@pytest.fixture
def feature():
    return {
        "type": "Feature",
        "id": "synthetic-test-1",
        "properties": {
            "time": 1577836800000,
            "updated": 1577836801000,
            "mag": 5.1,
            "magType": "mw",
            "type": "earthquake",
            "place": "SYNTHETIC TEST ONLY",
            "url": "https://example.test/event",
            "status": "reviewed",
        },
        "geometry": {"type": "Point", "coordinates": [125.0, 7.0, 12.0]},
    }


@pytest.fixture
def config():
    from seismoai.config import CONFIG

    return CONFIG | {
        "bounds": [122, 4, 128, 10],
        "cell_degrees": 3,
        "threshold": 4.5,
        "horizon_days": 7,
        "reporting_delay_days": 1,
    }


@pytest.fixture
def frame():
    import pandas as pd

    rows = []
    for i in range(900):
        rows.append(
            {
                "id": f"synthetic-{i}",
                "time": datetime(2018, 1, 1) + timedelta(days=i, hours=12),
                "latitude": 5.0 if i % 2 else 8.0,
                "longitude": 123.0 if i % 3 else 126.0,
                "magnitude": 4.5 + (i % 5) * 0.1,
                "depth": 10 + (i % 10),
                "event_type": "earthquake",
                "raw_hash": f"test-{i}",
            }
        )
    return pd.DataFrame(rows)
