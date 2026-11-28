"""Pinned global geological context; original sources and constituent differences retained."""

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shapely.geometry import mapping, shape

from seismoai.config import ROOT
from seismoai.durable import atomic_path, write_json
from seismoai.geology import structure_class

GEM_URL = "https://raw.githubusercontent.com/GEMScienceTools/gem-global-active-faults/56816508ad92fd6846dad1163b1c8c01376a2cd1/geojson/gem_active_faults_harmonized.geojson"
PLATE_URL = "https://raw.githubusercontent.com/fraxen/tectonicplates/339b0c56563c118307b1f4542703047f5f698fae/GeoJSON/PB2002_plates.json"


EXPECTED = {
    GEM_URL: "37babb516edfac22b5ae91744495d8546b3ae4676b4d4f68cc77da8222df20e1",
    PLATE_URL: "922918f970baf7e645821a4a728b945dbb5eeac1337d71d087fba021bcc79e21",
}


def cached_download(path, url):
    if path.exists():
        if url in EXPECTED and hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED[url]:
            raise ValueError("Cached geography checksum failed; preserve and inspect it")
        value = json.loads(path.read_text())
        if value.get("type") != "FeatureCollection":
            raise ValueError("Cached geography is invalid; preserve and inspect it")
        return
    with httpx.Client(timeout=90, follow_redirects=True) as client:
        with client.stream("GET", url) as response:
            response.raise_for_status()
            with atomic_path(path) as temporary:
                size = 0
                with temporary.open("wb") as handle:
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > 40 * 1024**2:
                            raise ValueError("Geological download exceeds 40 MiB budget")
                        handle.write(chunk)
                if url in EXPECTED and hashlib.sha256(temporary.read_bytes()).hexdigest() != EXPECTED[url]:
                    raise ValueError("Pinned geography checksum failed")
                if json.loads(temporary.read_text()).get("type") != "FeatureCollection":
                    raise ValueError("Invalid geographic source")


def acquired_time(name, source):
    manifest = ROOT / f"data/manifests/{name}.json"
    if manifest.exists():
        old = json.loads(manifest.read_text())
        if old.get("sha256") == hashlib.sha256(source.read_bytes()).hexdigest():
            return old["downloaded_at"]
    return datetime.fromtimestamp(source.stat().st_mtime, timezone.utc).isoformat()


def acquire():
    raw = ROOT / "data/raw/geology"
    out = ROOT / "data/processed/geology"
    raw.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    source = raw / "gem-global-harmonized.json"
    cached_download(source, GEM_URL)
    document = json.loads(source.read_text())
    features = []
    seen = set()
    for index, f in enumerate(document["features"]):
        p = f["properties"]
        if p.get("catalog_name") == "Bird 2003":
            continue  # Retained raw; plate boundaries belong to the independently attributed PB2002 layer.
        key = str(p.get("catalog_id") or index)
        if key in seen:
            key += ":" + str(index)
        seen.add(key)
        f["id"] = "g:" + key
        p["segment_id"] = f["id"]
        p["name"] = p.get("name") or "Unnamed mapped segment"
        p["source_catalog"] = p.get("catalog_name")
        f["bbox"] = list(shape(f["geometry"]).bounds)
        features.append(f)
    full = out / "global-faults.geojson"
    write_json(full, {"type": "FeatureCollection", "features": features})
    display = []
    for f in features:
        g = shape(f["geometry"]).simplify(0.025, preserve_topology=True)
        display.append(f | {"geometry": mapping(g)})
    simplified = out / "global-faults-display.geojson"
    write_json(simplified, {"type": "FeatureCollection", "features": display})
    write_json(
        ROOT / "data/manifests/global-faults.json",
        dict(
            dataset="GEM author-harmonized global active faults (non-PB2002 constituents)",
            provider="Styron & Pagani / GEM GAF-DB",
            source_url="https://raw.githubusercontent.com/GEMScienceTools/gem-global-active-faults/56816508ad92fd6846dad1163b1c8c01376a2cd1/geojson/gem_active_faults_harmonized.geojson",
            version="56816508ad92fd6846dad1163b1c8c01376a2cd1",
            license="CC BY-SA 4.0",
            license_url="https://creativecommons.org/licenses/by-sa/4.0/",
            downloaded_at=acquired_time("global-faults", source),
            raw_path=str(source.relative_to(ROOT)),
            sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            processed_path=str(full.relative_to(ROOT)),
            processed_sha256=hashlib.sha256(full.read_bytes()).hexdigest(),
            display_path=str(simplified.relative_to(ROOT)),
            display_sha256=hashlib.sha256(simplified.read_bytes()).hexdigest(),
            records=len(features),
            default_fault_query_records=sum(
                structure_class(f["properties"].get("slip_type")) == "fault_or_unclassified" for f in features
            ),
            retained_related_structures={
                "fold": sum(structure_class(f["properties"].get("slip_type")) == "fold" for f in features),
                "spreading_ridge": sum(
                    structure_class(f["properties"].get("slip_type")) == "ridge" for f in features
                ),
            },
            classification_note="Source slip_type is retained. Explicit folds/ridge excluded from default fault display/proximity; accessible with include_related=true. Missing movement stays unspecified.",
            raw_records=len(document["features"]),
            publication="2020 publication; source mapping dates vary",
            processing_version="global-2",
            limitations="Author harmonization may retain overlapping constituent interpretations; source catalog identifiers preserved. Bird 2003 features remain in raw and the separate plate layer. Incomplete fault inventory, nonuniform mapping scale. Simplified display is not a measurement geometry.",
        ),
    )
    src = raw / "plate-polygons.json"
    cached_download(src, PLATE_URL)
    p = out / "plate-polygons.geojson"
    data = json.loads(src.read_text())
    for f in data["features"]:
        f["id"] = f["properties"]["Code"]
    write_json(p, data)
    write_json(
        ROOT / "data/manifests/plate-polygons.json",
        dict(
            dataset="PB2002 plate polygons",
            provider="Bird (2003); Ahlenius / Nordpil (2014)",
            source_url="https://raw.githubusercontent.com/fraxen/tectonicplates/339b0c56563c118307b1f4542703047f5f698fae/GeoJSON/PB2002_plates.json",
            license="ODC-By 1.0",
            license_url="https://opendatacommons.org/licenses/by/1-0/",
            version="339b0c56563c118307b1f4542703047f5f698fae",
            downloaded_at=acquired_time("plate-polygons", src),
            sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
            processed_path=str(p.relative_to(ROOT)),
            processed_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
            records=len(data["features"]),
            publication="PB2002 / Bird 2003",
            limitations="Generalized plate model; not local hazard, fault plane or slab-depth geometry.",
        ),
    )
    source = ROOT / "data/raw/ui-country-extents.geojson"
    if not source.exists():
        meta = json.loads((ROOT / "data/manifests/ui-country-extents.json").read_text())
        EXPECTED[meta["source_url"]] = meta["raw_sha256"]
        cached_download(source, meta["source_url"])
    data = json.loads(source.read_text())
    p = out / "countries.geojson"
    for i, f in enumerate(data["features"]):
        props = f["properties"]
        code = props.get("ADM0_A3") or str(i)
        f["id"] = code
        f["properties"] = {
            "name": props.get("ADMIN") or props.get("NAME"),
            "code": code,
            "continent": props.get("CONTINENT"),
        }
        f["bbox"] = list(shape(f["geometry"]).bounds)
    write_json(p, data)
    write_json(
        ROOT / "data/manifests/global-countries.json",
        dict(
            dataset="Natural Earth country context",
            provider="Natural Earth",
            source_url="https://github.com/nvkelso/natural-earth-vector",
            license="Public domain",
            downloaded_at=json.loads((ROOT / "data/manifests/ui-country-extents.json").read_text())[
                "downloaded_at"
            ],
            sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            raw_path=str(source.relative_to(ROOT)),
            processed_path=str(p.relative_to(ROOT)),
            processed_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
            records=len(data["features"]),
            limitations="1:110m generalized political context; not authoritative borders; offshore EEZ not included.",
        ),
    )
    print({"global_faults": len(features), "plates": 54, "countries": len(data["features"])})


if __name__ == "__main__":
    acquire()
