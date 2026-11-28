"""Strictly past-only feature snapshots and half-open future target windows."""

import os
import uuid

import numpy as np
import pandas as pd

from .config import CONFIG, ROOT, utcnow
from .db import digest_json
from .durable import atomic_path, write_json

FEATURES = [
    "latitude",
    "longitude",
    "count_1d",
    "count_7d",
    "count_30d",
    "count_90d",
    "count_365d",
    "neighbor_7d",
    "mean_magnitude_30d",
    "max_magnitude_30d",
    "mean_depth_30d",
    "std_depth_30d",
    "days_since_event",
    "rate_ratio",
    "b_value_365d",
]


def cells(config=CONFIG):
    west, south, east, north = config["bounds"]
    size = config["cell_degrees"]
    result = []
    for i, lat in enumerate(np.arange(south, north, size)):
        for j, lon in enumerate(np.arange(west, east, size)):
            e, n = min(lon + size, east), min(lat + size, north)
            result.append(
                {
                    "id": f"{i}:{j}",
                    "row": i,
                    "col": j,
                    "latitude": float((lat + n) / 2),
                    "longitude": float((lon + e) / 2),
                    "bounds": [float(lon), float(lat), float(e), float(n)],
                }
            )
    return result


def catalog():
    frozen = os.getenv("SEISMOAI_CATALOG_SNAPSHOT")
    path = ROOT / (frozen or "data/processed/catalog.parquet")
    if not path.exists():
        raise ValueError("No real catalog. Run make data-sync or make bootstrap.")
    df = pd.read_parquet(path)
    df["time"] = pd.to_datetime(df.time).dt.tz_localize(None)
    filtered = df[(df.event_type == "earthquake") & df.magnitude.notna()]
    if not frozen:
        w, s, e, n = CONFIG["bounds"]
        b = CONFIG["buffer_degrees"]
        filtered = filtered[
            filtered.longitude.between(w - b, e + b)
            & filtered.latitude.between(s - b, n + b)
            & (filtered.magnitude >= CONFIG["download_min_magnitude"])
        ]
    return filtered if frozen else filtered.sort_values(["time", "id"], kind="stable")


def cell_events(frame, cell):
    w, s, e, n = cell["bounds"]
    return frame[
        (frame.latitude >= s) & (frame.latitude < n) & (frame.longitude >= w) & (frame.longitude < e)
    ]


def snapshot(frame, issuance, config=CONFIG, labels=True):
    from .science import b_value

    issuance = pd.Timestamp(issuance).tz_localize(None)
    cutoff = issuance - pd.Timedelta(days=config["reporting_delay_days"])
    threshold = config["threshold"]
    history = frame[
        (frame.time < cutoff)
        & (frame.time >= cutoff - pd.Timedelta(days=365))
        & (frame.magnitude >= threshold)
    ]
    target = (
        frame[
            (frame.time >= issuance)
            & (frame.time < issuance + pd.Timedelta(days=config["horizon_days"]))
            & (frame.magnitude >= threshold)
        ]
        if labels
        else frame.iloc[:0]
    )
    rows = []
    for cell in cells(config):
        past = cell_events(history, cell)
        counts = {
            f"count_{days}d": int((past.time >= cutoff - pd.Timedelta(days=days)).sum())
            for days in (1, 7, 30, 90, 365)
        }
        recent = past[past.time >= cutoff - pd.Timedelta(days=30)]
        known_depths = recent.depth.dropna()
        neighbor = history[
            (abs(history.latitude - cell["latitude"]) < config["cell_degrees"] * 1.5)
            & (abs(history.longitude - cell["longitude"]) < config["cell_degrees"] * 1.5)
            & (history.time >= cutoff - pd.Timedelta(days=7))
        ]
        b = b_value(past.magnitude.values, threshold)["b"]
        count = len(cell_events(target, cell))
        rows.append(
            dict(
                issuance=issuance,
                label_end=issuance + pd.Timedelta(days=config["horizon_days"]),
                feature_cutoff=cutoff,
                cell_id=cell["id"],
                latitude=cell["latitude"],
                longitude=cell["longitude"],
                **counts,
                neighbor_7d=max(0, len(neighbor) - counts["count_7d"]),
                mean_magnitude_30d=float(recent.magnitude.mean()) if len(recent) else 0,
                max_magnitude_30d=float(recent.magnitude.max()) if len(recent) else 0,
                mean_depth_30d=float(known_depths.mean()) if len(known_depths) else 0,
                std_depth_30d=float(known_depths.std(ddof=0)) if len(known_depths) else 0,
                days_since_event=min(365, float((cutoff - past.time.max()).total_seconds() / 86400))
                if len(past)
                else 365,
                rate_ratio=(counts["count_7d"] + 0.5) / (counts["count_90d"] * 7 / 90 + 0.5),
                b_value_365d=b if b is not None else 0,
                count=count,
                target=int(count > 0),
            )
        )
    return pd.DataFrame(rows)


def build_features(config=CONFIG):
    frame = catalog()
    start = max(
        pd.Timestamp(config["training_start"]) + pd.Timedelta(days=config["lookback_days"]),
        frame.time.min() + pd.Timedelta(days=config["lookback_days"]),
    )
    # Use ingestion time as observation boundary, never the last event time as exposure end.
    observation_end = pd.Timestamp(os.getenv("SEISMOAI_AS_OF", utcnow().isoformat()))
    if observation_end.tzinfo:
        observation_end = observation_end.tz_convert("UTC").tz_localize(None)
    end = observation_end - pd.Timedelta(days=config["horizon_days"] + config["reporting_delay_days"])
    dates = pd.date_range(start.normalize(), end.normalize(), freq=f"{config['step_days']}D")
    if len(dates) < 30:
        raise ValueError("At least 30 chronological issuance windows are required")
    tables = []
    for i, issue in enumerate(dates):
        tables.append(snapshot(frame, issue, config))
        if i % 100 == 0:
            print(f"features {i}/{len(dates)}", flush=True)
    samples = pd.concat(tables, ignore_index=True)
    generation = ROOT / "data/features/generations" / uuid.uuid4().hex
    generation.mkdir(parents=True)
    sample_path, snapshot_path = generation / "samples.parquet", generation / "catalog-snapshot.parquet"
    with atomic_path(sample_path) as temporary:
        samples.to_parquet(temporary, index=False)
    with atomic_path(snapshot_path) as temporary:
        frame.to_parquet(temporary, index=False)
    meta = {
        "config": config,
        "samples": len(samples),
        "windows": len(dates),
        "features": FEATURES,
        "positive_fraction": float(samples.target.mean()),
        "first_issue": str(dates.min()),
        "last_issue": str(dates.max()),
        "dataset_hash": digest_json(frame[["id", "raw_hash"]].values.tolist()),
        "catalog_snapshot": str(snapshot_path.relative_to(ROOT)),
        "samples_path": str(sample_path.relative_to(ROOT)),
        "observation_end": observation_end.isoformat(),
        "reporting_delay_days": config["reporting_delay_days"],
        "retrospective_revision_limitation": True,
    }
    write_json(ROOT / "data/features/metadata.json", meta)
    return meta


def split_samples(samples, horizon_days=7, reporting_delay_days=1):
    dates = sorted(samples.issuance.unique())
    if len(dates) < 30:
        raise ValueError("Insufficient chronological windows")
    train_end, cal_end, val_end = [dates[int(len(dates) * q)] for q in (0.6, 0.7, 0.8)]
    # Labels must have finished AND become available before the next partition begins.
    available = samples.label_end + pd.Timedelta(days=reporting_delay_days)
    train = samples[(samples.issuance < train_end) & (available <= train_end)]
    calibration = samples[
        (samples.issuance >= train_end) & (samples.issuance < cal_end) & (available <= cal_end)
    ]
    validation = samples[
        (samples.issuance >= cal_end) & (samples.issuance < val_end) & (available <= val_end)
    ]
    test = samples[samples.issuance >= val_end]
    for earlier, later in ((train, calibration), (calibration, validation), (validation, test)):
        if earlier.label_end.max() + pd.Timedelta(days=reporting_delay_days) > later.issuance.min():
            raise ValueError("Temporal leakage: labels not available at the next partition")
    return train, calibration, validation, test
