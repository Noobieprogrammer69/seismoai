"""Prospective comparisons use disjoint completed windows of identical configurations."""

import pandas as pd
from sqlalchemy import select

from .config import utcnow
from .db import Forecast, ForecastVerification, digest_json, session
from .evaluation import metrics


def report():
    now = utcnow()
    with session() as db:
        forecasts = db.scalars(select(Forecast).order_by(Forecast.issued_at)).all()
        revisions = db.scalars(select(ForecastVerification).order_by(ForecastVerification.evaluated_at)).all()
    latest = {r.forecast_id: r for r in revisions}
    revision_count = {}
    for r in revisions:
        revision_count[r.forecast_id] = revision_count.get(r.forecast_id, 0) + 1
    items, groups = [], {}
    for f in forecasts:
        p = f.payload
        verified = latest.get(f.id)
        validity = pd.Timestamp(p.get("valid_from", p["issued_at"])).tz_localize(None)
        state = (
            "verified"
            if verified
            else "pending_reporting_wait"
            if f.expires_at < now
            else "scheduled"
            if validity > now
            else "active"
        )
        items.append(
            {
                "id": f.id,
                "issued_at": p["issued_at"],
                "valid_from": p.get("valid_from"),
                "expires_at": p["expires_at"],
                "input_cutoff": p["input_cutoff"],
                "model_id": p["model_id"],
                "model_version": f.model_version,
                "magnitude_threshold": p["magnitude_threshold"],
                "horizon_days": p["horizon_days"],
                "state": state,
                "verification_versions": revision_count.get(f.id, 0),
                "verification": verified.result if verified else None,
                "sha256": f.digest,
                "legacy_timing": "valid_from" not in p,
            }
        )
        if verified and "valid_from" in p:
            key = digest_json(
                {
                    k: p[k]
                    for k in (
                        "model_id",
                        "model_version",
                        "bounds",
                        "cell_degrees",
                        "magnitude_threshold",
                        "horizon_days",
                    )
                }
            )
            groups.setdefault(key, []).append((f, verified, validity))
    scores = []
    for key, windows in groups.items():
        selected, end = [], None
        for f, v, start in sorted(windows, key=lambda x: x[2]):
            if end is None or start >= end:
                selected.append((f, v))
                end = f.expires_at
        counts, probability, expected = [], [], []
        for f, v in selected:
            counts.extend(v.result["counts"])
            probability.extend(c["probability"] for c in f.payload["cells"])
            expected.extend(c["expected_count"] for c in f.payload["cells"])
        enough = len(selected) >= 30 and sum(c > 0 for c in counts) >= 20
        scores.append(
            {
                "configuration": key,
                "model_version": selected[0][0].model_version,
                "disjoint_windows": len(selected),
                "status": "research_evidence" if enough else "insufficient_evidence",
                "metrics": metrics([c > 0 for c in counts], probability, counts, expected),
                "overlapping_windows_excluded": len(windows) - len(selected),
            }
        )
    return {
        "items": list(reversed(items)),
        "performance": scores,
        "status": "insufficient_evidence"
        if not scores or not any(s["status"] == "research_evidence" for s in scores)
        else "research_evidence",
        "completed_verification_versions": len(revisions),
        "limitations": [
            "Latest catalog verification version selected per forecast; earlier versions retained",
            "Disjoint windows selected greedily within identical model/version/geography/threshold/horizon",
            "Legacy forecasts archived after their nominal start excluded from prospective aggregate",
            "30 disjoint windows and 20 positives are minimum reporting gates, not proof of skill",
            "Baseline skill and uncertainty require sufficiently many comparable archived baselines; currently unavailable",
        ],
    }
