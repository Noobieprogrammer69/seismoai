import copy
from datetime import datetime

import httpx
import pytest
from sqlalchemy import func, select

from seismoai.db import EarthquakeEvent, SourceRecord, initialize, session
from seismoai.ingestion import USGSClient, normalize, validate_collection


def test_realistic_fields(feature):
    normalized = normalize(feature)
    assert normalized["time"] == datetime(2020, 1, 1)
    assert normalized["magnitude"] == 5.1
    assert normalized["latitude"] == 7
    assert len(normalized["raw_hash"]) == 64


@pytest.mark.parametrize("field,value", [("mag", float("nan")), ("mag", "large")])
def test_invalid_magnitude(feature, field, value):
    feature["properties"][field] = value
    with pytest.raises(ValueError):
        normalize(feature)


def test_extreme_valid_observations_retained(feature):
    feature["properties"]["mag"] = 9.5
    feature["geometry"]["coordinates"][2] = 720
    assert normalize(feature)["depth"] == 720
    assert normalize(feature)["magnitude"] == 9.5


def test_missing_depth_preserved(feature):
    feature["geometry"]["coordinates"][2] = None
    assert normalize(feature)["depth"] is None


def test_invalid_coordinates(feature):
    feature["geometry"]["coordinates"][1] = 95
    with pytest.raises(ValueError):
        normalize(feature)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"type": "FeatureCollection", "features": "wrong"},
        {"type": "FeatureCollection", "features": [], "metadata": {"status": 500}},
    ],
)
def test_bad_collection(payload):
    with pytest.raises(ValueError):
        validate_collection(payload)


def test_duplicate_revision_and_older_update(feature, monkeypatch, tmp_path):
    from seismoai import ingestion

    monkeypatch.setattr(ingestion, "ROOT", tmp_path)
    for folder in ("data/raw", "data/manifests"):
        (tmp_path / folder).mkdir(parents=True)
    initialize()
    payload = {"type": "FeatureCollection", "features": [feature]}
    first = ingestion.ingest_payload(payload, "https://example.test")
    second = ingestion.ingest_payload(payload, "https://example.test")
    revised = copy.deepcopy(feature)
    revised["properties"].update(mag=5.2, updated=1577836810000)
    third = ingestion.ingest_payload(dict(payload, features=[revised]), "https://example.test")
    fourth = ingestion.ingest_payload(payload, "https://example.test")
    assert first["inserted"] == second["unchanged"] == third["revised"] == fourth["unchanged"] == 1
    with session() as db:
        assert db.get(EarthquakeEvent, feature["id"]).magnitude == 5.2
        assert (
            db.scalar(
                select(func.count()).select_from(SourceRecord).where(SourceRecord.event_id == feature["id"])
            )
            == 2
        )


def test_http_backoff():
    calls, sleeps = [], []

    def handler(request):
        calls.append(request)
        return httpx.Response(503 if len(calls) < 3 else 200, text="10")

    client = USGSClient(transport=httpx.MockTransport(handler), sleep=sleeps.append)
    assert client.request("https://example.test/count").text == "10"
    assert sleeps == [1, 2]
    client.close()


def test_equal_update_feed_does_not_erase_catalog_uncertainty(feature, monkeypatch, tmp_path):
    from seismoai import ingestion

    monkeypatch.setattr(ingestion, "ROOT", tmp_path)
    initialize()
    detailed = copy.deepcopy(feature)
    detailed["id"] = "synthetic-equal-update-quality"
    detailed["properties"]["depthError"] = 1.2
    detailed["properties"]["magError"] = 0.1
    payload = {"type": "FeatureCollection", "features": [detailed]}
    ingestion.ingest_payload(payload, "https://example.test/catalog")
    feed = copy.deepcopy(detailed)
    del feed["properties"]["depthError"]
    del feed["properties"]["magError"]
    result = ingestion.ingest_payload(
        {"type": "FeatureCollection", "features": [feed]}, "https://example.test/feed"
    )
    assert result["unchanged"] == 1
    with session() as db:
        assert db.get(EarthquakeEvent, detailed["id"]).quality["depthError"] == 1.2


def test_http_4xx_not_retried():
    client = USGSClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(400)),
        sleep=lambda _: pytest.fail("Do not retry bad queries"),
    )
    with pytest.raises(httpx.HTTPStatusError):
        client.request("https://example.test")
    client.close()


def test_adaptive_partition_checkpoint_and_resume(monkeypatch, tmp_path):
    from seismoai import ingestion

    monkeypatch.setattr(ingestion, "ROOT", tmp_path)
    monkeypatch.setattr(ingestion, "export_catalog", lambda: None)
    (tmp_path / "data/manifests").mkdir(parents=True)
    queries = []

    def handler(request):
        queries.append(request)
        left = datetime.fromisoformat(request.url.params["starttime"])
        right = datetime.fromisoformat(request.url.params["endtime"])
        large = (right - left).days > 2
        return httpx.Response(200, text="20001" if large else "0")

    client = USGSClient(transport=httpx.MockTransport(handler))
    result = client.catalog(datetime(2000, 1, 1), datetime(2000, 1, 5))
    assert result["partitions"] == 2
    previous = len(queries)
    client.catalog(datetime(2000, 1, 1), datetime(2000, 1, 5))
    assert len(queries) == previous + 1  # Parent counted; completed child checkpoints skipped.
    client.close()
