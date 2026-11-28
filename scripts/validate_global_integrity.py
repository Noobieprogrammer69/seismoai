"""Read-only recovery audit against the protected pre-upgrade SQLite backup."""

import hashlib
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from seismoai.config import ROOT, utcnow
from seismoai.durable import write_json


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    baseline = ROOT / "artifacts/recovery/global-before"
    audit = json.loads((baseline / "reference-audit.json").read_text())
    assert all(sha(ROOT / name) == expected for name, expected in audit["files"].items())
    active = json.loads((ROOT / "artifacts/models/active.json").read_text())
    assert active == audit["active"], "Original active model changed"
    with sqlite3.connect(f"file:{ROOT / 'data/seismoai.db'}?mode=ro", uri=True) as db:
        db.execute("ATTACH DATABASE ? AS prior", (f"file:{baseline / 'catalog.db'}?mode=ro",))
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        missing = db.execute(
            "SELECT count(*) FROM prior.earthquakes p LEFT JOIN main.earthquakes c ON c.id=p.id WHERE c.id IS NULL"
        ).fetchone()[0]
        changed = db.execute(
            "SELECT count(*) FROM prior.forecasts p LEFT JOIN main.forecasts c ON c.id=p.id "
            "WHERE c.id IS NULL OR c.digest != p.digest OR c.payload != p.payload"
        ).fetchone()[0]
        assert missing == changed == 0, "Protected records or original forecast payloads changed"
        counts = {
            table: db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in (
                "earthquakes",
                "source_records",
                "forecasts",
                "competition_protocols",
                "competition_forecasts",
                "competition_verifications",
            )
        }
        original_records = db.execute("SELECT count(*) FROM prior.earthquakes").fetchone()[0]
        original_forecasts = db.execute("SELECT count(*) FROM prior.forecasts").fetchone()[0]
        coverage = db.execute("SELECT min(time),max(time) FROM earthquakes").fetchone()
        schema = db.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    source_files = {}
    for name in ("global-faults", "global-countries", "plate-polygons"):
        manifest = json.loads((ROOT / f"data/manifests/{name}.json").read_text())
        for key, expected in (
            ("raw_path", "sha256"),
            ("processed_path", "processed_sha256"),
            ("display_path", "display_sha256"),
        ):
            if manifest.get(key):
                source_files[manifest[key]] = sha(ROOT / manifest[key])
                assert source_files[manifest[key]] == manifest[expected]
    history = json.loads((ROOT / "data/manifests/global-history-1970-4.5.json").read_text())
    for partition in history["completed"].values():
        if partition["raw_hash"]:
            path = ROOT / f"data/raw/usgs-{partition['raw_hash']}.geojson"
            assert sha(path) == partition["raw_hash"], str(path)
    report = {
        "verified_at": utcnow().isoformat() + "Z",
        "database_integrity": "ok",
        "schema": schema,
        "database_counts": counts,
        "catalog_origin_coverage": coverage,
        "protected_original_event_ids": original_records,
        "missing_original_event_ids": missing,
        "protected_original_forecasts": original_forecasts,
        "changed_original_forecasts": changed,
        "preserved_model_and_experiment_files": len(audit["files"]),
        "active_model": active,
        "geological_files_verified": source_files,
        "historical_checkpoint": {
            "status": history["status"],
            "verified_partitions": len(history["completed"]),
            "downloaded_representations": history["records_downloaded_total"],
            "covered_period": [history["requested_start"], history["requested_end"]],
            "annual_parquet_files": len(list((ROOT / "data/processed/global").glob("year=*/catalog.parquet"))),
        },
        "note": "Current preferred event solutions may legitimately revise. Original IDs, model binaries and issued forecast payloads remain preserved. Acquisition floor is not a completeness assertion.",
    }
    write_json(ROOT / "artifacts/reports/global-integrity-validation.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
