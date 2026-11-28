"""Download the verified author-distributed public-domain USGS ComCat benchmark."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pandas as pd

root = Path(__file__).resolve().parents[1]
url = "https://raw.githubusercontent.com/ss15859/EarthquakeNPP/main/Datasets/ComCat/ComCat_catalog.csv"
target = root / "data/raw/benchmarks/ComCat_catalog.csv"
target.parent.mkdir(parents=True, exist_ok=True)
manifest_path = root / "data/manifests/earthquakenpp-comcat.json"
if target.exists() and manifest_path.exists():
    existing = json.loads(manifest_path.read_text())
    if hashlib.sha256(target.read_bytes()).hexdigest() != existing["checksum_sha256"]:
        raise ValueError(
            "Existing benchmark checksum mismatch. Preserve it and restore only the affected source file."
        )
    print(json.dumps(existing | {"reused_local_copy": True}, indent=2))
    raise SystemExit(0)
if not target.exists():
    # A checkpointed local raw file is never downloaded repeatedly.
    with httpx.stream("GET", url, follow_redirects=True, timeout=90) as response:
        response.raise_for_status()
        with target.with_suffix(".partial").open("wb") as handle:
            total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > 30 * 1024 * 1024:
                    raise ValueError("Benchmark download exceeds the 30 MiB budget")
                handle.write(chunk)
    target.with_suffix(".partial").replace(target)
frame = pd.read_csv(target, parse_dates=["time"])
if not {"id", "time", "longitude", "latitude", "magnitude"}.issubset(frame):
    raise ValueError("Unexpected benchmark schema")
manifest = {
    "dataset": "EarthquakeNPP ComCat author-distributed benchmark",
    "provider": "USGS ComCat / EarthquakeNPP authors",
    "source_url": url,
    "methodology_url": "https://arxiv.org/abs/2410.08226",
    "license": "USGS public-domain earthquake catalog; benchmark repository MIT code, dataset-specific terms in Datasets/README.md",
    "license_url": "https://github.com/ss15859/EarthquakeNPP/tree/main/Datasets",
    "downloaded_at": datetime.fromtimestamp(target.stat().st_mtime, timezone.utc).isoformat(),
    "download_timestamp_basis": "Raw file modification time; retained when a local copy is reused",
    "covered_time": [str(frame.time.min()), str(frame.time.max())],
    "bounds": [
        float(frame.longitude.min()),
        float(frame.latitude.min()),
        float(frame.longitude.max()),
        float(frame.latitude.max()),
    ],
    "record_count": len(frame),
    "format": "CSV",
    "checksum_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    "processing_version": "npp-acquisition-v1",
    "limitations": "California benchmark, not Philippine data. Separate research storage; original publication times unavailable.",
}
(root / "data/manifests/earthquakenpp-comcat.json").write_text(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
