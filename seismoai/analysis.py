import json

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

from .config import CONFIG, ROOT, utcnow
from .features import FEATURES, catalog, snapshot
from .science import b_value, completeness, fit_omori


def historical_analysis(bounds=None, start=None, end=None):
    west, south, east, north = bounds or CONFIG["bounds"]
    global_query = west < 114 or east > 130 or south < 2 or north > 24
    truncated = False
    if global_query:
        from datetime import datetime

        from .geography import rows_in

        rows, truncated = rows_in(
            (west, south, east, north),
            datetime.fromisoformat(start) if start else None,
            datetime.fromisoformat(end) if end else None,
            limit=50000,
        )
        frame = pd.DataFrame(
            [
                {
                    "id": r.id,
                    "time": r.time,
                    "latitude": r.latitude,
                    "longitude": r.longitude,
                    "depth": r.depth,
                    "magnitude": r.magnitude,
                }
                for r in rows
            ],
            columns=["id", "time", "latitude", "longitude", "depth", "magnitude"],
        )
        frame["time"] = pd.to_datetime(frame.time)
        frame = frame.sort_values("time")
    else:
        frame = catalog()
    frame = frame[
        (frame.longitude >= west)
        & (frame.longitude < east)
        & (frame.latitude >= south)
        & (frame.latitude < north)
    ]
    if start:
        frame = frame[frame.time >= pd.Timestamp(start)]
    if end:
        frame = frame[frame.time < pd.Timestamp(end)]
    monthly = frame.groupby(frame.time.dt.strftime("%Y-%m")).size()
    bins = np.arange(4, max(9, np.ceil(frame.magnitude.max()) + 0.5) if len(frame) else 9, 0.2)
    counts, edges = np.histogram(frame.magnitude, bins=bins)
    yearly = []
    for year, group in frame.groupby(frame.time.dt.year):
        mc = completeness(group.magnitude)
        yearly.append(
            {
                "year": int(year),
                "count": len(group),
                "mc_maxc": mc,
                **b_value(group.magnitude, max(CONFIG["threshold"], mc or CONFIG["threshold"])),
            }
        )
    intervals = frame.time.sort_values().diff().dt.total_seconds().dropna() / 3600
    interval_edges = [0, 1, 6, 12, 24, 72, 168, float("inf")]
    interval_counts, _ = np.histogram(intervals, bins=interval_edges)
    return {
        "records": len(frame),
        "truncated": truncated,
        "coverage": [frame.time.min().isoformat(), frame.time.max().isoformat()] if len(frame) else [],
        "interevent": [
            {"hours": name, "count": int(count)}
            for name, count in zip(
                ["<1", "1–6", "6–12", "12–24", "24–72", "72–168", ">168"], interval_counts, strict=True
            )
        ],
        "regional": [
            {"region": name, "count": int(((frame.latitude >= lo) & (frame.latitude < hi)).sum())}
            for name, lo, hi in (
                [("Northern hemisphere", 0, 90.001), ("Southern hemisphere", -90, 0)]
                if global_query
                else [
                    ("South · 4–10°N", 4, 10),
                    ("Central · 10–14°N", 10, 14),
                    ("North · 14–22°N", 14, 22),
                ]
            )
        ],
        "monthly": [{"date": k, "count": int(v)} for k, v in monthly.items()],
        "magnitude_frequency": [
            {"magnitude": round(float(edges[i]), 1), "count": int(v)} for i, v in enumerate(counts)
        ],
        "yearly_completeness": yearly,
        "b_value": b_value(frame.magnitude, CONFIG["threshold"]),
        "mc_maxc": completeness(frame.magnitude),
        "scatter": frame.dropna(subset=["magnitude", "depth"])
        .tail(1200)[["magnitude", "depth"]]
        .to_dict("records"),
        "limitations": "MAXC is descriptive and biased by differing regional M4 / global historical M4.5 and recent M2.5 acquisition floors. At most 50,000 latest events in global analyses. Mixed magnitude scales, spatial variation and changing reporting prevent a claim of catalog completeness.",
    }


def clusters():
    frame = catalog()
    frame = frame[frame.time >= pd.Timestamp(utcnow()) - pd.Timedelta(days=30)].copy()
    if len(frame) < 5:
        return {"items": [], "reason": "Insufficient recent observations"}
    coordinates = np.column_stack([np.radians(frame.latitude), np.radians(frame.longitude)])
    labels = DBSCAN(eps=80 / 6371.0088, min_samples=5, metric="haversine").fit_predict(coordinates)
    frame["cluster"] = labels
    result = []
    for cluster_id, group in frame[frame.cluster >= 0].groupby("cluster"):
        result.append(
            {
                "id": int(cluster_id),
                "count": len(group),
                "latitude": float(group.latitude.mean()),
                "longitude": float(group.longitude.mean()),
                "max_magnitude": float(group.magnitude.max()),
                "start": group.time.min().isoformat() + "Z",
                "end": group.time.max().isoformat() + "Z",
                "event_ids": group.id.tolist(),
            }
        )
    return {
        "items": result,
        "method": "DBSCAN: 80 km haversine radius, 5 events, preceding 30 days",
        "limitations": "Spatial concentrations only; not confirmed swarms, precursors or causal aftershock sequences.",
    }


def anomalies():
    from .anomaly_reference import active_reference

    reference = active_reference()
    if reference is None:
        return {
            "items": [],
            "reason": "No saved anomaly reference; run make train. No model is fitted by a public request.",
        }
    detector, manifest = reference
    now = snapshot(catalog(), utcnow(), labels=False)
    scores = -detector.decision_function(now[FEATURES])
    return {
        "items": [
            {
                "cell_id": str(row.cell_id),
                "score": float(scores[i]),
                "unusual": bool(scores[i] > 0),
                "count_7d": int(row.count_7d),
            }
            for i, row in now.iterrows()
        ],
        "method": manifest["method"],
        "training_samples": manifest["samples"],
        "limitations": "Experimental statistical observations. Monitoring changes and reporting artifacts can produce anomalies. No imminent-earthquake interpretation.",
    }


def aftershocks(event_id=None, horizon=7, threshold=4.5):
    """Bounded global candidate sequence; observed association is never confirmed causation."""
    import math
    from datetime import timedelta

    from geographiclib.geodesic import Geodesic
    from scipy.stats import poisson
    from sqlalchemy import select

    from .api import event_json
    from .db import EarthquakeEvent, session
    from .geography import rows_in
    from .science import occurrence_probability, omori_integral, rate_interval

    now = utcnow()
    with session() as db:
        parent = (
            db.get(EarthquakeEvent, event_id)
            if event_id
            else db.scalar(
                select(EarthquakeEvent)
                .where(
                    EarthquakeEvent.magnitude >= 6,
                    EarthquakeEvent.event_type == "earthquake",
                    EarthquakeEvent.time < now,
                )
                .order_by(EarthquakeEvent.time.desc())
                .limit(1)
            )
        )
    if parent is None or parent.event_type != "earthquake":
        return {"available": False, "events": [], "reason": "No matching acquired earthquake parent"}
    observed_end = min(now, parent.time + timedelta(days=90))
    duration = max(0, (observed_end - parent.time).total_seconds() / 86400)
    radius = 150
    delta = radius / 110
    angle = radius / 6335
    ld = (
        180
        if abs(parent.latitude) + math.degrees(angle) >= 90
        else math.degrees(math.asin(min(1, math.sin(angle) / math.cos(math.radians(parent.latitude)))))
    )
    bounds = (
        -180 if ld >= 180 else (parent.longitude - ld + 180) % 360 - 180,
        max(-90, parent.latitude - delta),
        180 if ld >= 180 else (parent.longitude + ld + 180) % 360 - 180,
        min(90, parent.latitude + delta),
    )
    candidates, truncated = rows_in(bounds, parent.time, observed_end, minimum=threshold, limit=10000)
    selected = []
    for r in candidates:
        distance = (
            Geodesic.WGS84.Inverse(parent.latitude, parent.longitude, r.latitude, r.longitude)["s12"] / 1000
        )
        if r.time > parent.time and distance <= radius:
            selected.append((r, distance))
    times = np.array([(r.time - parent.time).total_seconds() / 86400 for r, _ in selected])
    fit = fit_omori(times, duration, horizon)
    if fit.get("available"):
        interval = rate_interval(
            len(times),
            omori_integral(0, duration, fit["c_days"], fit["p"]),
            omori_integral(duration, duration + horizon, fit["c_days"], fit["p"]),
        )
        fit["expected_count_interval95_conditional_fixed_decay"] = interval
        fit["probability_interval95_conditional_fixed_decay"] = occurrence_probability(interval).tolist()
        fit["count_predictive_interval95_fixed_parameters"] = poisson.ppf(
            [0.025, 0.975], fit["expected_count"]
        ).tolist()
        fit["uncertainty_note"] = (
            "Rate confidence interval conditional on fitted decay shape; excludes c/p, sequence-membership and catalog uncertainty. Predictive interval assumes Poisson counts. No validated ETAS claim."
        )
    if truncated:
        fit = {"available": False, "reason": "Candidate query cap reached; no truncated fit issued"}
    valid_from = observed_end
    return {
        **fit,
        "parent": event_json(parent),
        "radius_km": radius,
        "minimum_magnitude": threshold,
        "horizon_days": horizon,
        "candidate_events": len(selected),
        "events": [
            event_json(r)
            | {
                "distance_from_parent_km": distance,
                "days_after_parent": (r.time - parent.time).total_seconds() / 86400,
            }
            for r, distance in selected[:2000]
        ],
        "observed_end": observed_end.isoformat() + "Z",
        "forecast_valid_from": valid_from.isoformat() + "Z",
        "forecast_expires_at": (valid_from + timedelta(days=horizon)).isoformat() + "Z",
        "forecast_is_historical": observed_end < now - timedelta(seconds=1),
        "evaluated": False,
        "association": "Time/radius candidates only; no official aftershock attribution. Events above the parent magnitude remain in the sample.",
        "limitations": "Single-parent temporal Omori fit, not full ETAS. Global acquired catalog threshold/coverage varies. No sequence-independent validation or proven forecast improvement. Observations older than 90 days produce a clearly historical extrapolation; not a current forecast.",
        "definition": f"At least one cataloged M{threshold}+ candidate within 150 km during the specified following {horizon} days, conditional on fitted Omori assumptions.",
    }


def read_report(name):
    path = ROOT / "artifacts/reports" / name
    return json.loads(path.read_text()) if path.exists() else None
