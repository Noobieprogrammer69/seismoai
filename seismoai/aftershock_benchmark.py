"""Frozen-model, development-period sequence evaluation; never a public forecast issue."""

import hashlib
import json
import time

import numpy as np
import pandas as pd
from scipy.stats import nbinom
from threadpoolctl import threadpool_limits

from . import etas
from .config import ROOT, utcnow
from .db import digest_json
from .durable import write_json
from .geology import G
from .resources import check


def counts_within(catalogs, point, radius_km, horizon, threshold):
    """Count each simulated catalog jointly; never add cell occurrence probabilities."""
    result = []
    for catalog in catalogs:
        selected = catalog[(catalog[:, 0] >= 0) & (catalog[:, 0] < horizon) & (catalog[:, 3] >= threshold)]
        result.append(
            sum(G.Inverse(point[1], point[0], row[2], row[1])["s12"] / 1000 <= radius_km for row in selected)
        )
    return np.asarray(result, dtype=int)


def probability_interval(successes, total):
    """Wilson interval for finite simulation error only, not model reliability."""
    z = 1.959963984540054
    p = successes / total
    scale = 1 + z**2 / total
    middle = (p + z**2 / (2 * total)) / scale
    width = z * np.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / scale
    return [float(max(0, middle - width)), float(min(1, middle + width))]


def select_cases(frame, start, end, maximum):
    candidates = frame[
        (frame.time >= pd.Timestamp(start)) & (frame.time < pd.Timestamp(end)) & (frame.magnitude >= 6.5)
    ].sort_values(["time", "id"])
    selected, eligible = [], pd.Timestamp.min
    for row in candidates.itertuples():
        if row.time < eligible:
            continue
        selected.append(
            {
                "id": row.id,
                "time": row.time.isoformat(),
                "longitude": float(row.longitude),
                "latitude": float(row.latitude),
                "magnitude": float(row.magnitude),
                "depth_km": float(row.depth) if pd.notna(row.depth) else None,
            }
        )
        eligible = row.time + pd.Timedelta(days=8, seconds=1)
        if len(selected) == maximum:
            break
    return selected


def run(repeats=64, maximum=6):
    if repeats not in (32, 64, 128) or not 1 <= maximum <= 8:
        raise ValueError("Lightweight budget: 32/64/128 catalogs and 1–8 sequences")
    initial_resources = check()
    source = ROOT / "artifacts/research/v2-20261126T101650-9d6f32"
    spec = json.loads((source / "etas.json").read_text())
    frame = pd.read_parquet(source / "catalog-snapshot.parquet")
    frame["time"] = pd.to_datetime(frame.time).dt.tz_localize(None)
    frame = etas.prepare(frame[frame.event_type == "earthquake"], spec["config"])
    cases = select_cases(frame, "2023-08-11", "2024-08-24", maximum)
    assert pd.Timestamp(spec["end"]) < pd.Timestamp("2023-08-11")
    protocol = {
        "purpose": "Exploratory development-period independent-from-fit candidate sequence benchmark",
        "model": "Frozen restricted regional ETAS, not a full author ETAS replication",
        "period": ["2023-08-11", "2024-08-24"],
        "final_test_period_used": False,
        "cases": cases,
        "selection": "All time-ordered M6.5+ candidates, 8-day separation; no outcome-based selection",
        "horizons_days": [1, 3, 7],
        "radius_km": 100,
        "threshold": spec["config"]["threshold"],
        "domain": spec["config"]["bounds"],
        "catalog_simulations": repeats,
        "seed": 42,
        "issuance": "Main event origin +1 day +1 second; data cutoff issuance -1 day",
        "background": "365 days strictly before main-event origin; Jeffreys Gamma-Poisson predictive baseline (shape count+0.5)",
        "sources": {
            name: hashlib.sha256((source / name).read_bytes()).hexdigest()
            for name in ("etas.json", "catalog-snapshot.parquet")
        },
        "code_sha256": hashlib.sha256(__import__("pathlib").Path(__file__).read_bytes()).hexdigest(),
    }
    identity = digest_json(protocol)
    directory = ROOT / "artifacts/research" / ("aftershock-dev-" + identity[:16])
    directory.mkdir(parents=True, exist_ok=True)
    protocol_path = directory / "protocol.json"
    if protocol_path.exists():
        assert json.loads(protocol_path.read_text()) == protocol
    else:
        write_json(protocol_path, protocol, replace=False)
    results, tick = [], time.perf_counter()
    for i, case in enumerate(cases):
        stage = directory / (case["id"] + ".json")
        if stage.exists():
            saved = json.loads(stage.read_text())
            if saved.get("status") == "completed" and saved.get("protocol_hash") == identity:
                results.append(saved)
                continue
        check()
        write_json(stage, {"status": "running", "protocol_hash": identity, "event": case})
        started = time.perf_counter()
        origin = pd.Timestamp(case["time"])
        issuance = origin + pd.Timedelta(days=1, seconds=1)
        cutoff = issuance - pd.Timedelta(days=1)
        history = frame[frame.time < cutoff]
        with threadpool_limits(2):
            simulations = etas.simulate(
                spec, history, issuance, 7, repeats=repeats, seed=42 + i, max_events=5000
            )
        point = [case["longitude"], case["latitude"]]
        future = frame[(frame.time >= issuance) & (frame.time < issuance + pd.Timedelta(days=7))]
        background = frame[(frame.time >= origin - pd.Timedelta(days=365)) & (frame.time < origin)]

        def inside(rows):
            return (
                rows[
                    [
                        G.Inverse(point[1], point[0], row.latitude, row.longitude)["s12"] / 1000 <= 100
                        for row in rows.itertuples()
                    ]
                ]
                if len(rows)
                else rows
            )

        future, background = inside(future), inside(background)
        horizons = []
        for horizon in protocol["horizons_days"]:
            counts = counts_within(simulations, point, 100, horizon, protocol["threshold"])
            observed = int((future.time < issuance + pd.Timedelta(days=horizon)).sum())
            shape, chance = len(background) + 0.5, 365 / (365 + horizon)
            horizons.append(
                {
                    "days": horizon,
                    "observed_count": observed,
                    "etas": {
                        "probability": float((counts > 0).mean()),
                        "expected_count": float(counts.mean()),
                        "predictive_count_interval95": np.quantile(
                            counts, [0.025, 0.975], method="inverted_cdf"
                        ).tolist(),
                        "simulation_probability_interval95": probability_interval(
                            int((counts > 0).sum()), repeats
                        ),
                    },
                    "background": {
                        "probability": float(-np.expm1(shape * np.log(chance))),
                        "expected_count": float(shape * horizon / 365),
                        "predictive_count_interval95": nbinom.ppf([0.025, 0.975], shape, chance).tolist(),
                    },
                }
            )
        saved = {
            "status": "completed",
            "protocol_hash": identity,
            "event": case,
            "issuance": issuance.isoformat(),
            "input_cutoff": cutoff.isoformat(),
            "history_events": len(history),
            "background_events": len(background),
            "horizons": horizons,
            "seconds": time.perf_counter() - started,
        }
        write_json(stage, saved)
        results.append(saved)
        print(
            json.dumps(
                {
                    "completed": len(results),
                    "total": len(cases),
                    "event_id": case["id"],
                    "seconds": saved["seconds"],
                }
            ),
            flush=True,
        )
    scores = []
    for index, horizon in enumerate(protocol["horizons_days"]):
        row = {"horizon_days": horizon, "sequence_windows": len(results)}
        for name in ("etas", "background"):
            cases_h = [r["horizons"][index] for r in results]
            y = np.array([r["observed_count"] > 0 for r in cases_h], dtype=int)
            p = np.clip([r[name]["probability"] for r in cases_h], 1e-7, 1 - 1e-7)
            row[name] = {
                "brier": float(np.mean((p - y) ** 2)),
                "log_loss": float(np.mean(-y * np.log(p) - (1 - y) * np.log1p(-p))),
                "count_mae": float(
                    np.mean([abs(r[name]["expected_count"] - r["observed_count"]) for r in cases_h])
                ),
                "count_interval_coverage95": float(
                    np.mean(
                        [
                            r[name]["predictive_count_interval95"][0]
                            <= r["observed_count"]
                            <= r[name]["predictive_count_interval95"][1]
                            for r in cases_h
                        ]
                    )
                ),
            }
        scores.append(row)
    report = {
        "status": "completed",
        "created_at": utcnow().isoformat() + "Z",
        "protocol": protocol,
        "protocol_hash": identity,
        "sequences": results,
        "scores": scores,
        "seconds_this_invocation": time.perf_counter() - tick,
        "initial_resources": initial_resources,
        "final_resources": check(),
        "retrained": False,
        "promoted": False,
        "evidence": "Insufficient independent sample for skill or promotion; development-period exploratory comparison only",
        "limitations": [
            "Origins/preferred revisions stand in for unavailable historical publication times; a one-day cutoff is only a sensitivity assumption.",
            "Candidate membership is radius/time based, not an official aftershock attribution. Domain clips the radius at research bounds.",
            "Immediate post-event completeness and magnitude homogenization are not independently established.",
            "Monte Carlo intervals quantify simulation error; ETAS parameter/model uncertainty is not included.",
            "Horizon windows within a sequence overlap and are reported separately. Few disjoint sequences cannot establish general forecasting skill.",
            "RF cell probabilities have no validated joint radius contract and are not summed for an invalid comparison.",
        ],
    }
    write_json(directory / "report.json", report)
    write_json(
        ROOT / "artifacts/research/aftershock-benchmark-latest.json",
        {
            "directory": str(directory.relative_to(ROOT)),
            "sha256": hashlib.sha256((directory / "report.json").read_bytes()).hexdigest(),
        },
    )
    return report
