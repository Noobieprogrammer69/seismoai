"""Fetch metadata for one existing event using the same bounded, resumable API adapter."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from seismoai.db import EarthquakeEvent, session
from seismoai.event_products import intelligence

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("event_id")
args = parser.parse_args()
with session() as db:
    if not db.get(EarthquakeEvent, args.event_id):
        parser.error("Event must exist in the actual local catalog")
result = intelligence(args.event_id)
print(
    json.dumps(
        {
            "event_id": args.event_id,
            "available": result["available"],
            "reason": result.get("reason"),
            "metadata": result.get("metadata"),
            "product_types": [
                {"type": p["type"], "versions": len(p["versions"])} for p in result["products"]
            ],
            "local_revisions": len(result["revisions"]["items"]),
        },
        indent=2,
    )
)
if not result["available"]:
    raise SystemExit(1)
