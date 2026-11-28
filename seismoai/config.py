import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(variable, "2")
for folder in (
    "data/raw",
    "data/processed",
    "data/features",
    "data/manifests",
    "artifacts/models",
    "artifacts/reports",
    "artifacts/forecasts",
    "artifacts/checkpoints",
):
    (ROOT / folder).mkdir(parents=True, exist_ok=True)
CONFIG = json.loads((ROOT / os.getenv("SEISMOAI_CONFIG", "configs/lightweight.json")).read_text())
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'data/seismoai.db'}")
DISCLAIMER = "SeismoAI is an experimental earthquake forecasting and seismic research platform. Its outputs are probabilistic research estimates and are not guaranteed predictions, certified early warnings, or official disaster advisories. Always follow guidance from official authorities."


def utcnow():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).replace(tzinfo=None)
