"""Isolated synthetic provider fixtures; never catalog observations or production imagery."""

import copy
from datetime import timedelta

import httpx
import pytest

from seismoai import street_profile as science
from seismoai import street_services as service


def karta_row():
    return {
        "id": "123",
        "lat": "14.6",
        "lng": "121",
        "shotDate": "2020-01-01 01:00:00",
        "sequenceId": "10",
        "sequenceIndex": 41,
        "heading": "90",
        "projection": "PLANE",
        "autoImgProcessingStatus": "FINISHED",
        "autoImgProcessingResult": "BLURRED",
        "fileurlLTh": "https://storage1.openstreetcam.org/test-only.jpg",
        "sequence": {"userId": 7},
    }


def test_karta_privacy_dates_and_real_metadata():
    row = karta_row()
    result = service.normalize_karta(row)
    assert result["captured_at"] == row["shotDate"] and "unspecified" in result["capture_timezone"]
    assert not result["panorama"] and result["heading"] == 90
    assert result["provider_metadata"] == row
    public = service.normalize_karta(
        row | {"fileurl": "https://storage1.openstreetcam.org/unblurred-original.jpg"}
    )
    assert "fileurl" not in public["provider_metadata"]
    for field, value in (
        ("autoImgProcessingResult", "UNBLURRED"),
        ("lat", "nan"),
        ("fileurlLTh", "http://storage1.openstreetcam.org/a"),
    ):
        bad = row | {field: value}
        assert service.normalize_karta(bad) is None
    assert service.normalize_karta(row | {"sequence": {"status": "deleted"}}) is None


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.test/a",
        "https://user@storage1.openstreetcam.org/a",
        "https://storage1.openstreetcam.org:444/a",
        "file:///etc/passwd",
        "javascript:alert(1)",
    ],
)
def test_image_link_restrictions(url):
    assert service.safe_image_url(url) is None


def test_karta_outside_radius_not_false_absence(monkeypatch):
    monkeypatch.setattr(
        service, "request_json", lambda *a: {"status": {"apiCode": 600}, "result": {"data": [karta_row()]}}
    )
    result = service.karta("nearby", 0, 0, 250)
    assert result["status"] == "unavailable" and not result["images"]
    assert result["discarded_outside_radius"] == 1


def test_karta_source_indices_not_page_offsets(monkeypatch):
    calls = []

    def response(provider, url, params):
        calls.append(params.copy())
        index = params["sequenceIndex"]
        return {
            "status": {"apiCode": 600},
            "result": {"data": [karta_row() | {"id": str(index), "sequenceIndex": index}]},
        }

    monkeypatch.setattr(service, "request_json", response)
    result = service.karta("sequence", sequence="10", index=41)
    assert [v["sequence_index"] for v in result["images"]] == [40, 41, 42]
    assert {p["sequenceIndex"] for p in calls} == {40, 41, 42}
    assert all(p["page"] == 1 for p in calls)


def test_metadata_cache_url_identity_and_crash_recovery(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "CACHE", tmp_path)
    monkeypatch.setattr(service.time, "sleep", lambda _: None)
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(200, json={"path": request.url.path})

    client = httpx.Client
    monkeypatch.setattr(
        service.httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(handle), **kw)
    )
    first = service.request_json("kartaview", service.KV + "1", {})
    assert first == service.request_json("kartaview", service.KV + "1", {}) and len(calls) == 1
    assert first != service.request_json("kartaview", service.KV + "2", {})
    cache = next(p for p in tmp_path.glob("*.json") if p.name != "budget.json")
    cache.write_text("{interrupted disposable cache")
    service.request_json("kartaview", service.KV + "1", {})
    service.request_json("kartaview", service.KV + "2", {})
    assert len(calls) == 3


def test_budget_blocks_remote_requests(tmp_path, monkeypatch):
    import json
    import time

    monkeypatch.setattr(service, "CACHE", tmp_path)
    (tmp_path / "budget.json").write_text(json.dumps({"geocode": [time.time()] * 60}))
    with pytest.raises(ValueError, match="budget"):
        service.request_json("geocode", service.GEOCODE, {"q": "TEST ONLY"})


def pano():
    return {
        "id": "11111111-1111-4111-8111-111111111111",
        "collection": "22222222-2222-4222-8222-222222222222",
        "geometry": {"type": "Point", "coordinates": [179.999, 0]},
        "assets": {"sd": {"href": "https://panoramax.openstreetmap.fr/derivates/test-only/sd.jpg"}},
        "providers": [{"name": "SYNTHETIC TEST ONLY", "roles": ["producer"]}],
        "links": [],
        "properties": {
            "geovisio:status": "ready",
            "geovisio:visibility": "anyone",
            "license": "CC-BY-SA-4.0",
            "datetime": "2020-01-01T00:00:00Z",
            "pers:interior_orientation": {"field_of_view": 360},
        },
    }


def test_panoramax_not_aspect_ratio_guessing_or_unknown_license():
    row = pano()
    assert service.normalize_panoramax(row)["panorama"]
    bad = copy.deepcopy(row)
    bad["properties"]["pers:interior_orientation"] = {"sensor_array_dimensions": [2048, 1024]}
    assert not service.normalize_panoramax(bad)["panorama"]
    for field, value in (
        ("license", "all-rights-reserved"),
        ("geovisio:visibility", "private"),
        ("geovisio:status", "processing"),
    ):
        bad = copy.deepcopy(row)
        bad["properties"][field] = value
        assert service.normalize_panoramax(bad) is None
    bad = copy.deepcopy(row)
    bad["assets"]["sd"]["href"] = "https://arbitrary-host.test/photo.jpg"
    assert service.normalize_panoramax(bad) is None


def test_panoramax_date_line_and_actual_radius(monkeypatch):
    calls = []

    def response(provider, url, params):
        calls.append(params)
        return {"features": [pano()]}

    monkeypatch.setattr(service, "request_json", response)
    result = service.panoramax("nearby", 0, -179.999, 500)
    assert result["images"] and all(v["distance_m"] < 500 for v in result["images"])
    assert len(calls) == 2
    assert all(float(p["bbox"].split(",")[0]) <= float(p["bbox"].split(",")[2]) for p in calls)


def test_profile_uses_actual_coords_excludes_future_and_handles_dateline(monkeypatch):
    from seismoai import geology, global_geology
    from seismoai.db import EarthquakeEvent, initialize, session

    initialize()
    science._profile.cache_clear()
    empty = {
        "items": [],
        "measurement": {"type": "FeatureCollection", "features": []},
        "method": "TEST ONLY",
        "limitations": "SYNTHETIC missing inventory",
    }
    monkeypatch.setattr(global_geology, "proximity", lambda *a: copy.deepcopy(empty))
    monkeypatch.setattr(geology, "proximity", lambda *a: copy.deepcopy(empty))
    monkeypatch.setattr(science, "context", lambda _: {"features": []})
    monkeypatch.setattr(science, "boundary_parts", lambda: [])
    now = science.utcnow()
    with session() as db:
        for key, lon, at in [
            ("west", 179.999, now - timedelta(days=1)),
            ("east", -179.999, now - timedelta(days=2)),
            ("future", 179.999, now + timedelta(days=1)),
            ("distant", 170, now - timedelta(days=1)),
        ]:
            db.add(
                EarthquakeEvent(
                    id="synthetic-street-" + key,
                    time=at,
                    updated=at,
                    latitude=0,
                    longitude=lon,
                    depth=10,
                    magnitude=5,
                    event_type="earthquake",
                    source="TEST ONLY",
                    raw_hash=key,
                )
            )
    result = science.profile(0, 180, 1, 30, 4.5)
    assert {v["id"] for v in result["events"]} == {"synthetic-street-west", "synthetic-street-east"}
    assert result["count"] == 2 and result["recorded_rate_ratio"] is None
    assert not result["faults"]["items"] and result["query"]["radius_km"] == 1
    assert all(v["epicentral_distance_km"] <= 1 for v in result["events"])
    assert not result["hazard"]["available"]
    answer = science.explain("Is this building safe?", result)
    assert "cannot establish building safety" in answer["paragraphs"][0]
    science._profile.cache_clear()


def test_street_input_gates_and_section_geodesic():
    from test_api import request

    for path in (
        "/api/street/profile?latitude=91&longitude=1",
        "/api/street/nearby?latitude=0&longitude=0&radius_m=1000",
        "/api/street/images/bad",
        "/api/geocode?q=%20%20%20",
        "/api/street/panoramax/images/not-a-uuid",
        "/api/street/profile?latitude=0&longitude=0&inventory=efsm20",
    ):
        assert request("GET", path).status_code == 422
    result = request("GET", "/api/street/section?latitude=89&longitude=179.9&bearing=90&length_km=300").json()
    length = (
        service.G.Inverse(
            result["start_latitude"],
            result["start_longitude"],
            result["end_latitude"],
            result["end_longitude"],
        )["s12"]
        / 1000
    )
    assert length == pytest.approx(300, abs=1e-6)
