"""Read-only live HTTP checks; scientific values come from the actual local database."""

import json
import os

import httpx

from seismoai.config import ROOT, utcnow
from seismoai.durable import write_json
from seismoai.geology import G


def main():
    base = os.environ.get("SEISMOAI_API_URL", "http://127.0.0.1:8000")
    report = {"checked_at": utcnow().isoformat() + "Z", "profiles": []}
    with httpx.Client(base_url=base, timeout=35) as client:
        assert client.get("/api/health").is_success
        for name, lat, lon in [
            ("Manila", 14.5995, 120.9842),
            ("Davao", 7.0638, 125.6085),
            ("Paris", 48.85702, 2.35313),
            ("Pacific", 0, -140),
        ]:
            params = {
                "latitude": lat,
                "longitude": lon,
                "radius_km": 50,
                "days": 3650,
                "minimum": 4.5,
                "inventory": "global",
            }
            response = client.get("/api/street/profile", params=params)
            response.raise_for_status()
            data = response.json()
            assert all(0 <= v["epicentral_distance_km"] <= 50 for v in data["events"])
            assert all(v["time"] <= data["query"]["end"] for v in data["events"])
            assert data["query"]["latitude"] == lat and data["query"]["longitude"] == lon
            assert not data["hazard"]["available"]
            nearest = [
                f
                for f in data["geometry"]["features"]
                if f["properties"].get("meaning") == "Calculated nearest point on acquired mapped fault trace"
            ]
            assert len(nearest) == min(1, len(data["faults"]["items"]))
            if nearest:
                assert nearest[0]["geometry"]["coordinates"] == data["faults"]["items"][0]["nearest_point"]
            if name in ("Paris", "Pacific"):
                assert not data["forecast"]["available"]
            answer = client.get(
                "/api/street/assistant", params=params | {"question": "What is the nearest mapped fault?"}
            )
            answer.raise_for_status()
            assert answer.json()["data_hash"] == data["data_hash"]
            report["profiles"].append(
                {
                    "name": name,
                    "query": data["query"],
                    "count": data["count"],
                    "displayed": len(data["events"]),
                    "data_hash": data["data_hash"],
                    "nearest_fault": data["faults"]["items"][0] if data["faults"]["items"] else None,
                    "forecast_available": data["forecast"]["available"],
                    "forecast_reason": data["forecast"].get("reason"),
                    "truncated": data["candidate_limit_reached"],
                }
            )
        section = client.get(
            "/api/street/section",
            params={"latitude": 89, "longitude": 179.9, "length_km": 300, "bearing": 90},
        ).json()
        length = (
            G.Inverse(
                section["start_latitude"],
                section["start_longitude"],
                section["end_latitude"],
                section["end_longitude"],
            )["s12"]
            / 1000
        )
        assert abs(length - 300) < 1e-6
        report["polar_dateline_section_km"] = length
        assert client.get("/api/geocode", params={"q": "   "}).status_code == 422
        geocode = client.get("/api/geocode", params={"q": "Davao City Hall, Philippines"})
        report["explicit_geocoder"] = {
            "status": geocode.status_code,
            "result_count": len(geocode.json().get("items", [])),
            "body": geocode.json(),
        }
        assert geocode.status_code in (
            200,
            503,
        )  # Document a public-service failure, never invent an address.
    write_json(ROOT / "artifacts/reports/street-api-validation.json", report)
    print(json.dumps({k: v for k, v in report.items() if k != "profiles"}, indent=2))
    print("Verified actual profiles:", [(p["name"], p["count"]) for p in report["profiles"]])


if __name__ == "__main__":
    main()
