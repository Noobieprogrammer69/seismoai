import argparse
import json
import logging
import sqlite3
from datetime import datetime

from .config import CONFIG, ROOT, utcnow
from .db import initialize


def main():
    parser = argparse.ArgumentParser(description="SeismoAI reproducible research pipeline")
    parser.add_argument(
        "command",
        choices=[
            "global-sync",
            "competition-register",
            "competition-issue",
            "competition-evaluate",
            "global-history",
            "init",
            "sync",
            "import",
            "status",
            "features",
            "train",
            "backtest",
            "forecast",
            "evaluate",
            "bootstrap",
            "scheduler",
            "rollback",
            "backup",
            "stations",
            "research-v2",
        ],
    )
    parser.add_argument("--max-records", type=int, default=30000)
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--file")
    parser.add_argument("--source-url")
    parser.add_argument("--mode", choices=["baseline", "ml", "dl", "all"], default="all")
    parser.add_argument("--architectures", default="gru,lstm,tcn")
    parser.add_argument("--version")
    parser.add_argument("--repeats", type=int, default=128)
    parser.add_argument("--benchmark", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    from .resources import execution_guard

    with execution_guard(args.command):
        initialize()
        result = {}
        if args.command.startswith("competition-"):
            from . import competition
            from .prospective_quality import evaluate_checked

            result = {
                "competition-register": competition.register,
                "competition-issue": competition.issue,
                "competition-evaluate": evaluate_checked,
            }[args.command]()
        if args.command == "global-sync":
            from .global_catalog import sync_global

            result = sync_global()
        if args.command == "global-history":
            from .global_catalog import history

            if not 100 <= args.max_records <= 100000:
                parser.error("--max-records must be 100..100000")
            result = history(int(args.start or 1970), max_records=args.max_records)
        if args.command == "research-v2":
            from .research_v2 import recover_completed, run

            if not 32 <= args.repeats <= 1024:
                parser.error("--repeats must be between 32 and 1024")
            if args.resume:
                if not args.version:
                    parser.error("--resume requires --version")
                result = recover_completed(args.version)
            else:
                result = run(args.repeats, args.version or "20261126T140435-189f16", args.benchmark)
        if args.command in ("sync", "bootstrap"):
            from .ingestion import USGSClient

            client = USGSClient()
            try:
                from sqlalchemy import func, select

                from .db import EarthquakeEvent, session

                with session() as db:
                    existing = db.scalar(select(func.count()).select_from(EarthquakeEvent))
                if existing and args.start is None:
                    result = client.sync()
                else:
                    result = client.catalog(
                        datetime.fromisoformat(args.start or CONFIG["training_start"]),
                        datetime.fromisoformat(args.end) if args.end else utcnow(),
                    )
            finally:
                client.close()
        if args.command == "import":
            from .ingestion import import_file

            if not args.file:
                parser.error("--file is required")
            result = import_file(
                args.file, args.source_url or "https://earthquake.usgs.gov/fdsnws/event/1/query"
            )
        if args.command in ("features", "bootstrap"):
            from .features import build_features

            result = build_features()
        if args.command in ("train", "bootstrap"):
            from .training import train

            if args.resume and not args.version:
                parser.error("--resume requires --version of the interrupted run")
            report = train(
                args.mode,
                architectures=tuple(args.architectures.split(",")),
                resume_version=args.version if args.resume else None,
            )
            result = {
                "version": report["version"],
                "seconds": report["total_seconds"],
                "selected": report["selected_model"],
                "test_results": {
                    k: {
                        m: v
                        for m, v in r.items()
                        if m in ("brier", "brier_skill", "log_loss", "pr_auc", "n", "positives")
                    }
                    for k, r in report["test_results"].items()
                },
            }
        if args.command in ("backtest", "bootstrap"):
            from .training import walk_forward

            result = walk_forward()
        if args.command in ("forecast", "bootstrap"):
            from .forecasting import issue_forecast

            forecast = issue_forecast()
            result = {
                "forecast_id": forecast["id"],
                "model": forecast["model_id"],
                "cells": len(forecast["cells"]),
                "expires_at": forecast["expires_at"],
            }
        if args.command == "evaluate":
            from .forecasting import evaluate_expired

            result = evaluate_expired()
        if args.command == "status":
            from .api import data_status, system_status

            result = {"data": data_status(), "system": system_status()}
        if args.command == "scheduler":
            from .scheduler import run

            run()
        if args.command == "rollback":
            from .forecasting import rollback

            if not args.version:
                parser.error("--version is required")
            result = rollback(args.version)
        if args.command == "backup":
            from .config import DATABASE_URL

            if not DATABASE_URL.startswith("sqlite:"):
                parser.error("Use pg_dump for PostgreSQL backups")
            target = ROOT / "artifacts" / f"backup-{utcnow():%Y%m%dT%H%M%S}.db"
            with sqlite3.connect(ROOT / "data/seismoai.db") as source, sqlite3.connect(target) as destination:
                source.backup(destination)
            result = {"backup": str(target)}
        if args.command == "stations":
            from .waveform import discover_stations

            result = discover_stations()
        print(json.dumps(result, indent=2, default=str, allow_nan=False))


if __name__ == "__main__":
    main()
