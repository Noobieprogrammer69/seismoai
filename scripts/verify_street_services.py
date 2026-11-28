"""Explicit bounded provider verification. Reuse completed stages; no model/catalog changes."""

import argparse
import fcntl
import hashlib
import json
import re
import time
from pathlib import Path
from uuid import uuid4

import httpx

from seismoai import street_services
from seismoai.config import ROOT, utcnow
from seismoai.durable import atomic_path, write_json
from seismoai.street_services import karta, panoramax

SCHEMA = "street-verification-v2"


class CheckpointError(ValueError):
    """Never silently repeat public requests when existing evidence cannot be reused."""


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def verification_identity(cases):
    sources = [
        "scripts/verify_street_services.py",
        "seismoai/street_services.py",
        "seismoai/config.py",
        "seismoai/durable.py",
        "seismoai/geology.py",
    ]
    return {
        "schema": SCHEMA,
        "cases": [list(case) for case in cases],
        "radius_m": 250,
        "sample_limit": 3,
        "providers": {"kartaview": street_services.KV, "panoramax": street_services.PANORAMAX},
        "asset_max_bytes": 2 * 1024**2,
        "timeouts_seconds": {"asset": [25, 8], "delivery": [8, 5]},
        "source_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in sources},
    }


def envelope(identity, payload):
    return {
        "schema": SCHEMA,
        "identity": identity,
        "identity_sha256": digest(identity),
        "payload": payload,
        "payload_sha256": digest(payload),
    }


def read_checkpoint(path, identity=None):
    try:
        item = json.loads(path.read_text())
        if (
            not isinstance(item, dict)
            or item.get("schema") != SCHEMA
            or not isinstance(item.get("identity"), dict)
            or "payload" not in item
            or item.get("identity_sha256") != digest(item.get("identity"))
            or item.get("payload_sha256") != digest(item.get("payload"))
            or (identity is not None and item["identity"] != identity)
        ):
            raise ValueError("identity or integrity mismatch")
        return item
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise CheckpointError(
            f"Cannot reuse {path.name}: invalid or incompatible checkpoint. "
            "Evidence remains intact; inspect it or use --refresh for a separate run."
        ) from error


def preserve_file(path, folder):
    """Keep exact previous bytes, including corrupt evidence, before intentional replacement."""
    if not path.exists():
        return
    raw = path.read_bytes()
    destination = folder / (hashlib.sha256(raw).hexdigest() + ".json")
    if not destination.exists():
        with atomic_path(destination, replace=False) as temporary:
            temporary.write_bytes(raw)


class CheckpointRun:
    """Run-specific immutable stages; explicit refresh preserves all earlier evidence."""

    def __init__(self, folder, identity, refresh=False):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.identity = identity
        pointer = self.folder / "current-v2.json"
        self.pointer = pointer
        self.stages = {}
        if refresh:
            preserve_file(pointer, self.folder / "pointer-history")
        elif pointer.exists():
            saved = read_checkpoint(pointer, identity)["payload"]
            run_id = saved.get("run_id") if isinstance(saved, dict) else None
            if not isinstance(run_id, str) or not re.fullmatch(r"[a-f0-9]{32}", run_id):
                raise CheckpointError("Invalid run identifier; evidence preserved. Use --refresh.")
            self.run_id = run_id
            self.path = self.folder / "runs-v2" / run_id
            if not self.path.is_dir():
                raise CheckpointError("Run directory missing; use --refresh instead of implicit redownload.")
            registered = saved.get("stages")
            if not isinstance(registered, dict):
                raise CheckpointError("Invalid stage registry; evidence preserved. Use --refresh.")
            for name, checksum in registered.items():
                if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
                    raise CheckpointError("Invalid registered stage name; use --refresh.")
                path = self.path / (name + ".json")
                if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
                    raise CheckpointError(
                        "Registered stage missing or altered; preserved evidence requires --refresh."
                    )
            # Inspect even later stages before permitting any new provider requests.
            for stage in self.path.glob("*.json"):
                saved_stage = read_checkpoint(stage)
                stage_identity = saved_stage["identity"]
                if (
                    not isinstance(stage_identity, dict)
                    or stage_identity.get("run_identity_sha256") != digest(identity)
                    or stage_identity.get("stage") != stage.stem
                ):
                    raise CheckpointError("Stage belongs to another run identity; use --refresh.")
                self.stages[stage.stem] = hashlib.sha256(stage.read_bytes()).hexdigest()
            # A crash after the immutable stage commit but before registry commit is recoverable.
            if self.stages != registered:
                self.commit_registry()
            return
        elif any(self.folder.glob("*.json")) or (self.folder / "runs-v2").exists():
            raise CheckpointError(
                "Legacy or orphaned evidence has no matching current identity. It remains intact. "
                "Use --refresh explicitly to create a separate verification run."
            )
        run_id = uuid4().hex
        self.run_id = run_id
        self.path = self.folder / "runs-v2" / run_id
        self.path.mkdir(parents=True)
        self.commit_registry()

    def commit_registry(self):
        write_json(self.pointer, envelope(self.identity, {"run_id": self.run_id, "stages": self.stages}))

    def stage_identity(self, name, inputs):
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
            raise ValueError("Invalid checkpoint stage name")
        return {"run_identity_sha256": digest(self.identity), "stage": name, "input": inputs}

    def load(self, name, inputs):
        path = self.path / (name + ".json")
        identity = self.stage_identity(name, inputs)
        return read_checkpoint(path, identity)["payload"] if path.exists() else None

    def save(self, name, inputs, payload):
        path = self.path / (name + ".json")
        write_json(path, envelope(self.stage_identity(name, inputs), payload), replace=False)
        self.stages[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.commit_registry()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Explicitly start a new isolated run, preserving all earlier evidence",
    )
    args = parser.parse_args()
    folder = ROOT / "artifacts/reports/street-verification"
    folder.mkdir(parents=True, exist_ok=True)
    cases = [
        ("Manila", 14.5995, 120.9842),
        ("Davao", 7.0638, 125.6085),
        ("Paris", 48.85702, 2.35313),
        ("Berlin", 52.52, 13.405),
        ("Jakarta", -6.1939, 106.8494),
        ("Pacific", 0, -140),
    ]
    # Cross-process exclusion also protects the current pointer and manifest publication.
    with (folder / ".verification.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(2, "Another verification owns this folder; no requests were started.\n")
        try:
            verify_cases(folder, cases, args.refresh)
        except CheckpointError as error:
            parser.exit(2, f"{error}\n")


def verify_cases(folder, cases, refresh=False):
    """Called under the CLI's folder lock; split out for isolated offline verification."""
    identity = verification_identity(cases)
    run = CheckpointRun(folder, identity, refresh)
    results = []

    for name, lat, lon in cases:
        query = {"latitude": lat, "longitude": lon, "radius_m": 250}
        result = run.load(name.lower(), query)
        if result is None:
            result = {
                "location": name,
                "query": {"latitude": lat, "longitude": lon, "radius_m": 250},
                "checked_at": utcnow().isoformat() + "Z",
                "providers": [],
            }
            for provider, method in [("kartaview", karta), ("panoramax", panoramax)]:
                start = time.monotonic()
                data = method("nearby", lat, lon, 250)
                result["providers"].append(
                    {
                        "provider": provider,
                        "status": data["status"],
                        "positions": len(data["images"]),
                        "seconds": time.monotonic() - start,
                        "reason": data.get("reason"),
                        "sample": [
                            {k: v for k, v in image.items() if k != "provider_metadata"}
                            for image in data["images"][:3]
                        ],
                    }
                )
            run.save(name.lower(), query, result)
        results.append(result)
        print(name, [(p["provider"], p["status"], p["positions"]) for p in result["providers"]], flush=True)
    example = next(
        (
            p["sample"][0]
            for r in results
            for p in r["providers"]
            if p["provider"] == "panoramax" and p["sample"] and p["sample"][0]["panorama"]
        ),
        None,
    )
    asset = run.load("asset", example)
    if asset is None:
        if example:
            try:
                with httpx.Client(timeout=httpx.Timeout(25, connect=8), follow_redirects=False) as client:
                    with client.stream("GET", example["image_url"]) as response:
                        response.raise_for_status()
                        size = 0
                        asset_digest = hashlib.sha256()
                        for chunk in response.iter_bytes():
                            size += len(chunk)
                            if size > 2 * 1024**2:
                                raise ValueError("Asset verification exceeded2MiB budget")
                            asset_digest.update(chunk)
                        run.save(
                            "asset",
                            example,
                            {
                                "provider": example["provider"],
                                "id": example["id"],
                                "captured_at": example["captured_at"],
                                "url": example["image_url"],
                                "status": response.status_code,
                                "bytes": size,
                                "sha256": asset_digest.hexdigest(),
                                "content_type": response.headers.get("content-type"),
                                "cors": response.headers.get("access-control-allow-origin"),
                                "checked_at": utcnow().isoformat() + "Z",
                                "image_saved": False,
                            },
                        )
            except (httpx.HTTPError, ValueError) as error:
                run.save(
                    "asset",
                    example,
                    {"available": False, "error_class": type(error).__name__, "image_saved": False},
                )
        else:
            run.save(
                "asset",
                example,
                {"available": False, "reason": "No sampled panorama available", "image_saved": False},
            )
        asset = run.load("asset", example)
    delivery_inputs = [
        {
            "location": case["location"],
            "provider": provider["provider"],
            "id": provider["sample"][0]["id"],
            "url": provider["sample"][0]["image_url"],
        }
        for case in results
        for provider in case["providers"]
        if provider["sample"]
    ]
    delivery = run.load("delivery", delivery_inputs)
    if delivery is None:
        delivery = []
        for case in results:
            for provider in case["providers"]:
                if not provider["sample"]:
                    continue
                image = provider["sample"][0]
                record = {
                    "location": case["location"],
                    "provider": provider["provider"],
                    "image_id": image["id"],
                    "url": image["image_url"],
                    "checked_at": utcnow().isoformat() + "Z",
                }
                try:
                    with httpx.Client(timeout=httpx.Timeout(8, connect=5), follow_redirects=False) as client:
                        response = client.head(image["image_url"])
                        record.update(
                            status=response.status_code,
                            content_type=response.headers.get("content-type"),
                            content_length=response.headers.get("content-length"),
                        )
                except httpx.HTTPError as error:
                    record["error_class"] = type(error).__name__
                delivery.append(record)
        run.save("delivery", delivery_inputs, delivery)
    manifest = {
        "name": "Street imagery service verification",
        "checked_at": utcnow().isoformat() + "Z",
        "format": "JSON metadata only",
        "processing_version": SCHEMA,
        "verification_identity": identity,
        "verification_identity_sha256": digest(identity),
        "checkpoint_run": str(run.path.relative_to(folder)),
        "cases": results,
        "stage_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in run.path.glob("*.json")},
        "asset": asset,
        "delivery": delivery,
        "mapillary": "Not tested by this keyless-provider verifier; own client token required",
        "limitations": "Bounded point probes are not country-wide coverage. Metadata is not image delivery. No photograph used in forecasting; partial fault inventories and archived-cell gates retained.",
        "license_reference": "FREE_SERVICES.md",
    }
    manifest_path = ROOT / "data/manifests/street-services-verification.json"
    preserve_file(manifest_path, folder / "manifest-history")
    write_json(manifest_path, manifest)


if __name__ == "__main__":
    main()
