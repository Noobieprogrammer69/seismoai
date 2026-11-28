"""Restore interrupted competition exports from the canonical append-only database."""

import json
import re
import uuid

from sqlalchemy import select

from .config import ROOT
from .db import CompetitionForecast, CompetitionProtocol, digest_json, session
from .durable import write_json


def recover():
    restored = []
    with session() as db:
        for model, folder in ((CompetitionProtocol, "protocols"), (CompetitionForecast, "windows")):
            for row in db.scalars(select(model)).yield_per(100):
                if not re.fullmatch(r"[a-f0-9]{32}|[a-f0-9]{64}", row.id):
                    raise ValueError("Unsafe competition archive identifier")
                payload = dict(row.payload)
                checksum = payload.pop("sha256", None)
                if checksum != digest_json(payload):
                    raise ValueError("Canonical competition archive checksum failed")
                path = ROOT / "artifacts/competition" / folder / (row.id + ".json")
                if path.exists():
                    try:
                        if json.loads(path.read_text()) == row.payload:
                            continue
                    except (ValueError, OSError):
                        pass
                    path.rename(path.with_suffix(".json.corrupt-" + uuid.uuid4().hex))
                write_json(path, row.payload, replace=False)
                restored.append(row.id)
    return restored
