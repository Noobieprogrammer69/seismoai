"""Acquire pinned, licensed geological reference layers. No fault inference/digitization."""

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx

from seismoai.config import ROOT
from seismoai.durable import atomic_path, write_json

GEM = "56816508ad92fd6846dad1163b1c8c01376a2cd1"
PB = "339b0c56563c118307b1f4542703047f5f698fae"


def acquire():
    raw = ROOT / "data/raw/geology"
    out = ROOT / "data/processed/geology"
    raw.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    # Reuse the already acquired, public-domain reference gazetteer.
    places = ROOT / "apps/web/public/places-naturalearth.json"
    if places.exists():
        reference = out / "reference-places.json"
        write_json(reference, json.loads(places.read_text()))
        source_meta = json.loads((ROOT / "data/manifests/ui-gazetteer.json").read_text())
        write_json(
            ROOT / "data/manifests/geology-reference-places.json",
            dict(
                dataset="Natural Earth reference settlements reused for geological context",
                provider=source_meta["provider"],
                source_url=source_meta["source_url"],
                license=source_meta["license"],
                downloaded_at=source_meta["downloaded_at"],
                records=len(json.loads(reference.read_text())),
                processed_path=str(reference.relative_to(ROOT)),
                processed_sha256=hashlib.sha256(reference.read_bytes()).hexdigest(),
                processing_version="copied existing acquired coordinates",
                limitations="Reference settlement points, not a complete municipality inventory or official boundaries",
            ),
        )
    sources = [
        (
            "gem-faults",
            f"https://raw.githubusercontent.com/GEMScienceTools/gem-global-active-faults/{GEM}/geojson/gem_active_faults.geojson",
            "GEM / Styron & Pagani (2020)",
            "CC BY-SA 4.0",
            GEM,
        ),
        (
            "plate-boundaries",
            f"https://raw.githubusercontent.com/fraxen/tectonicplates/{PB}/GeoJSON/PB2002_boundaries.json",
            "Bird (2003); Ahlenius / Nordpil conversion (2014)",
            "ODC-By 1.0",
            PB,
        ),
    ]
    with httpx.Client(timeout=90, follow_redirects=True) as client:
        for name, url, provider, license_name, version in sources:
            manifest_path = ROOT / f"data/manifests/{name}.json"
            target = raw / f"{name}-{version}.json"
            old = json.loads(manifest_path.read_text()) if manifest_path.exists() else None
            if target.exists() and old and hashlib.sha256(target.read_bytes()).hexdigest() == old["sha256"]:
                payload = target.read_bytes()
                downloaded = old["downloaded_at"]
            else:
                response = client.get(url)
                response.raise_for_status()
                payload = response.content
                if len(payload) > 20_000_000:
                    raise ValueError("Dataset exceeds 20 MB acquisition budget")
                document = json.loads(payload)
                assert document["type"] == "FeatureCollection"
                with atomic_path(target) as tmp:
                    tmp.write_bytes(payload)
                downloaded = datetime.now(timezone.utc).isoformat()
            document = json.loads(payload)
            if name == "gem-faults":

                def points(f):
                    g = f["geometry"]
                    return (
                        g["coordinates"]
                        if g["type"] == "LineString"
                        else [p for line in g["coordinates"] for p in line]
                    )

                features = [
                    f for f in document["features"] if f["properties"].get("catalog_name") == "philippines"
                ]
            else:
                features = document["features"]
            for index, feature in enumerate(features):
                feature["id"] = index
                feature["properties"]["segment_id"] = str(index)
            derived = out / f"{name}.geojson"
            write_json(derived, {"type": "FeatureCollection", "features": features})
            license_url = (
                f"https://raw.githubusercontent.com/GEMScienceTools/gem-global-active-faults/{GEM}/LICENSE.txt"
                if name == "gem-faults"
                else f"https://raw.githubusercontent.com/fraxen/tectonicplates/{PB}/LICENSE.md"
            )
            license_path = out / f"{name}-LICENSE.txt"
            if not (license_path.exists() and old and old.get("license_url") == license_url):
                license_response = client.get(license_url)
                license_response.raise_for_status()
                with atomic_path(license_path) as tmp:
                    tmp.write_text(license_response.text)
            write_json(
                manifest_path,
                dict(
                    dataset=name,
                    provider=provider,
                    source_url=url,
                    license=license_name,
                    license_url=license_url,
                    license_sha256=hashlib.sha256(license_path.read_bytes()).hexdigest(),
                    version=version,
                    downloaded_at=downloaded,
                    raw_path=str(target.relative_to(ROOT)),
                    sha256=hashlib.sha256(payload).hexdigest(),
                    records=len(features),
                    original_records=len(document["features"]),
                    format="GeoJSON WGS84",
                    processed_path=str(derived.relative_to(ROOT)),
                    processed_sha256=hashlib.sha256(derived.read_bytes()).hexdigest(),
                    processing_version="geology-2",
                    geographic_region="GEM Philippines constituent only; overlapping regional/global compilations excluded"
                    if name == "gem-faults"
                    else "Global",
                    publication="2020 compilation; constituent mapping dates vary"
                    if name == "gem-faults"
                    else "PB2002; paper 2003; conversion 2014",
                    limitations="Reference-scale mapping, incomplete inventory; no parcel precision, rupture attribution, hazard zones or rupture timing. Segment lengths are mapped geometry, not future rupture length.",
                ),
            )
            print(name, len(features), len(payload), "bytes")
            print("example properties:", features[0]["properties"])


if __name__ == "__main__":
    acquire()
