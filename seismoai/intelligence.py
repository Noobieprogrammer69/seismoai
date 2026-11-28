"""Read-only observed summaries with explicitly matched historical comparisons."""

from datetime import timedelta

from sqlalchemy import select

from .config import utcnow
from .db import EarthquakeEvent, session


def overview(bounds, days=7):
    from .api import event_json

    now = utcnow()
    start = now - timedelta(days=days)
    reference_start = start - timedelta(days=364)
    w, s, e, n = bounds
    minimum = 4.5 if (e - w > 30 or n - s > 30) else 4.0
    with session() as db:
        rows = db.scalars(
            select(EarthquakeEvent)
            .where(
                EarthquakeEvent.longitude.between(w, e),
                EarthquakeEvent.latitude.between(s, n),
                EarthquakeEvent.time >= reference_start,
                EarthquakeEvent.time < now,
                EarthquakeEvent.magnitude >= minimum,
                EarthquakeEvent.event_type == "earthquake",
            )
            .order_by(EarthquakeEvent.time.desc())
        ).all()
    recent = [r for r in rows if r.time >= start]
    reference = [r for r in rows if r.time < start]
    expected = len(reference) / 364 * days
    count = len(recent)
    trend = "higher than" if count > expected else "lower than" if count < expected else "equal to"
    summaries = [
        f"{count} cataloged M{minimum:.1f}+ earthquakes were recorded in this research extent during the past {days} days. The preceding 364-day catalog rate corresponds to {expected:.1f} events per {days} days; the recent count is {trend} that descriptive average. This is not a significance test or evidence of an imminent larger earthquake."
    ]
    largest = max(recent, key=lambda x: x.magnitude, default=None)
    significant = next((r for r in recent if r.magnitude >= 5), None)
    deep = sum(r.depth is not None and r.depth >= 300 for r in recent)
    if recent:
        summaries.append(
            f"{deep} of {count} recent events have reported depths of at least 300 km. Depth is where rupture began beneath the surface; it is not a direct measure of shaking at your location."
        )
    by_day = {}
    for i in range(days):
        by_day[(start + timedelta(days=i)).strftime("%Y-%m-%d")] = 0
    for r in recent:
        day = r.time.strftime("%Y-%m-%d")
        by_day[day] = by_day.get(day, 0) + 1
    return {
        "generated_at": now.isoformat() + "Z",
        "period_days": days,
        "start": start.isoformat() + "Z",
        "end": now.isoformat() + "Z",
        "bounds": bounds,
        "minimum_magnitude": minimum,
        "count": count,
        "historical_expected": expected,
        "reference_count": len(reference),
        "reference_days": 364,
        "strongest": event_json(largest) if largest else None,
        "latest_significant": event_json(significant) if significant else None,
        "significant_definition": "M5.0+ within selected period; descriptive threshold, not a warning",
        "recent": [event_json(r) for r in recent[:12]],
        "map_events": [event_json(r) for r in recent[:500]],
        "map_limit": 500,
        "timeline": [{"date": k, "count": v} for k, v in sorted(by_day.items())],
        "summaries": summaries,
        "limitations": "Acquired USGS catalog; global historical M4.5+ / recent M2.5+ and regional M4+ floors differ. Matched-threshold comparisons remain descriptive, not all locally detected events. Reference period may contain sequences and reporting changes; magnitude completeness is unverified. Counts use origin times in the current revised catalog.",
    }
