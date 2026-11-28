"""Integrity-checked optional research reports; public reads never launch experiments."""

import hashlib
import json

from .config import ROOT


def aftershock_report():
    pointer = ROOT / "artifacts/research/aftershock-benchmark-latest.json"
    if not pointer.exists():
        return {"available": False, "reason": "No completed development aftershock benchmark"}
    try:
        entry = json.loads(pointer.read_text())
        directory = (ROOT / entry["directory"]).resolve()
        if not directory.is_relative_to((ROOT / "artifacts/research").resolve()):
            raise ValueError("Invalid report directory")
        payload = (directory / "report.json").read_bytes()
        if hashlib.sha256(payload).hexdigest() != entry["sha256"]:
            raise ValueError("Report checksum failed")
        report = json.loads(payload)
        if report["status"] != "completed":
            raise ValueError("Benchmark incomplete")
        return report | {"available": True, "report_sha256": entry["sha256"]}
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {"available": False, "reason": str(error)}
