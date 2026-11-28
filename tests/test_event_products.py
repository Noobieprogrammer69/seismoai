"""Synthetic provider fixtures only; never insert them into the research catalog."""

import json

import httpx
import pytest

from seismoai import event_products as products


def detail():
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [125, 7, 10]},
        "id": "synthetic-products-test",
        "properties": {
            "ids": ",synthetic-products-test,",
            "updated": 1700000000000,
            "url": "https://earthquake.usgs.gov/earthquakes/eventpage/synthetic-products-test",
            "products": {
                "shakemap": [
                    {
                        "source": "synthetic-test-only",
                        "code": "not-real",
                        "status": "DELETE",
                        "updateTime": 1700000001000,
                    },
                    {
                        "source": "synthetic-test-only",
                        "code": "not-real",
                        "status": "UPDATE",
                        "preferredWeight": 10,
                        "updateTime": 1700000000000,
                        "properties": {"review-status": "TEST ONLY"},
                        "contents": {
                            "test.txt": {
                                "url": "https://earthquake.usgs.gov/product/test.txt",
                                "contentType": "text/plain",
                                "length": 10,
                            },
                            "unsafe": {"url": "javascript:alert(1)"},
                        },
                    },
                ],
                "general-link": [{"status": "UPDATE", "properties": [], "contents": []}],
            },
        },
    }


def test_product_versions_empty_arrays_and_safe_links():
    result = products.summarize(detail())
    p = next(v for v in result if v["type"] == "shakemap")
    assert p["withdrawn_versions"] == 1 and len(p["versions"]) == 1
    assert len(p["versions"][0]["links"]) == 1
    assert p["versions"][0]["updated_at"].endswith("Z")
    assert result[1]["versions"][0]["links"] == []
    assert not any(p["type"] == "oaf" for p in result)  # Never invent unavailable products.


@pytest.mark.parametrize(
    "url",
    [
        "http://earthquake.usgs.gov/a",
        "javascript:alert(1)",
        "https://earthquake.usgs.gov.evil.test/a",
        "https://x@earthquake.usgs.gov/a",
        "file:///etc/passwd",
    ],
)
def test_content_links_never_expose_unsafe_schemes_or_hosts(url):
    assert products.safe_url(url) is None


def test_event_identity_and_path_traversal_rejected():
    with pytest.raises(ValueError):
        products.validate(detail(), "another-event")
    for name in ("../outside", "a/b", "x?eventid=another"):
        with pytest.raises(ValueError):
            products.identifier(name)


def test_cached_response_verified_reused_and_corruption_preserved(tmp_path, monkeypatch):
    monkeypatch.setattr(products, "ROOT", tmp_path)
    (tmp_path / "artifacts").mkdir()
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=detail())

    client = httpx.Client
    monkeypatch.setattr(
        products.httpx, "Client", lambda **kwargs: client(transport=httpx.MockTransport(handler), **kwargs)
    )
    first = products.acquire("synthetic-products-test")
    second = products.acquire("synthetic-products-test")
    assert first == second and len(calls) == 1
    assert calls[0].url.host == "earthquake.usgs.gov"
    assert calls[0].url.params["eventid"] == "synthetic-products-test"
    raw = tmp_path / first[1]["raw_path"]
    raw.write_text("corrupted test fixture")
    with pytest.raises(ValueError, match="checksum"):
        products.acquire("synthetic-products-test")
    assert raw.read_text() == "corrupted test fixture" and len(calls) == 1


def test_persistent_request_budget_blocks_remote_download(tmp_path, monkeypatch):
    monkeypatch.setattr(products, "ROOT", tmp_path)
    (tmp_path / "artifacts").mkdir()
    path = tmp_path / "data/manifests/event-products/download-budget.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"attempts": [products.utcnow().isoformat() + "Z"] * 20}))
    with pytest.raises(ValueError, match="budget"):
        products.acquire("synthetic-products-test")


def test_missing_provider_still_returns_local_revision_history(monkeypatch):
    monkeypatch.setattr(products, "revisions", lambda _: {"items": [], "meaning": "TEST ONLY"})
    monkeypatch.setattr(
        products, "acquire", lambda _: (_ for _ in ()).throw(ValueError("TEST missing source"))
    )
    monkeypatch.setattr(products, "cached", lambda _: None)
    result = products.intelligence("synthetic-products-test")
    assert not result["available"] and result["products"] == []
    assert result["revisions"]["meaning"] == "TEST ONLY"
    assert "publication archive" in result["limitations"]


def test_local_revision_times_are_distinct_from_origin_and_provider_updates(feature):
    from datetime import datetime, timedelta

    from seismoai.db import SourceRecord, initialize, session

    initialize()
    first = datetime(2026, 1, 1)
    with session() as db:
        for i in range(2):
            payload = json.loads(json.dumps(feature))
            payload["properties"]["mag"] = 5.1 + i * 0.1
            db.add(
                SourceRecord(
                    id=f"synthetic-revision:{i}",
                    event_id="synthetic-revision-test",
                    provider="SYNTHETIC TEST ONLY",
                    received_at=first + timedelta(hours=i),
                    payload=payload,
                )
            )
    result = products.revisions("synthetic-revision-test")
    assert len(result["items"]) == 2
    assert result["items"][0]["magnitude"] == pytest.approx(5.1)
    assert result["items"][1]["magnitude"] == pytest.approx(5.2)
    assert result["items"][0]["received_at"] != result["items"][0]["origin_time"]


def test_product_route_requires_an_existing_catalog_event():
    from test_api import request

    assert request("GET", "/api/earthquakes/synthetic-missing-event/products").status_code == 404
    assert request("GET", "/api/earthquakes/synthetic-missing-event/revisions").status_code == 404
