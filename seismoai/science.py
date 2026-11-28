import math

import numpy as np
from scipy.optimize import minimize
from scipy.stats import chi2, poisson


def occurrence_probability(expected_count):
    return -np.expm1(-np.maximum(0, np.asarray(expected_count, dtype=float)))


def rate_interval(count, exposure, horizon, confidence=0.95):
    """Garwood interval for a stationary Poisson mean, conditional on its assumptions."""
    alpha = 1 - confidence
    low = 0 if count == 0 else chi2.ppf(alpha / 2, 2 * count) / 2
    high = chi2.ppf(1 - alpha / 2, 2 * (count + 1)) / 2
    return [float(low / exposure * horizon), float(high / exposure * horizon)]


def completeness(magnitudes, width=0.1):
    """MAXC descriptive estimator; a truncated catalog cannot establish true completeness."""
    m = np.asarray(magnitudes, dtype=float)
    m = m[np.isfinite(m)]
    if len(m) < 50:
        return None
    bins = np.arange(math.floor(m.min() / width) * width - width / 2, m.max() + width * 1.5, width)
    counts, edges = np.histogram(m, bins=bins)
    return float(round((edges[np.argmax(counts)] + edges[np.argmax(counts) + 1]) / 2, 2))


def b_value(magnitudes, mc, bin_width=0.1):
    m = np.asarray(magnitudes, dtype=float)
    m = m[np.isfinite(m) & (m >= mc - bin_width / 2)]
    denominator = m.mean() - (mc - bin_width / 2) if len(m) else 0
    if len(m) < 30 or denominator <= 0:
        return {"b": None, "standard_error": None, "n": len(m)}
    b = np.log10(np.e) / denominator
    error = 2.30 * b * b * np.sqrt(np.sum((m - m.mean()) ** 2) / (len(m) * (len(m) - 1)))
    return {"b": float(b), "standard_error": float(error), "n": len(m)}


def haversine(lat1, lon1, lat2, lon2):
    a1, o1, a2, o2 = np.radians([lat1, lon1, lat2, lon2])
    a = np.sin((a2 - a1) / 2) ** 2 + np.cos(a1) * np.cos(a2) * np.sin((o2 - o1) / 2) ** 2
    return float(6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1))))


def omori_integral(t0, t1, c, p):
    if abs(p - 1) < 1e-7:
        return np.log((t1 + c) / (t0 + c))
    return ((t1 + c) ** (1 - p) - (t0 + c) ** (1 - p)) / (1 - p)


def fit_omori(times_days, observation_end, forecast_days=7):
    """MLE for a bounded candidate sequence, conditional on a single parent; not ETAS."""
    t = np.asarray(times_days, dtype=float)
    t = t[(t > 0) & (t <= observation_end)]
    if len(t) < 20 or observation_end <= 0:
        return {"available": False, "reason": "At least 20 candidate aftershocks are required."}

    def objective(theta):
        c, p = np.exp(theta)
        integral = omori_integral(0, observation_end, c, p)
        k = len(t) / integral
        return float(k * integral - len(t) * np.log(k) + p * np.log(t + c).sum())

    result = minimize(
        objective,
        np.log([0.05, 1.1]),
        bounds=[(np.log(0.001), np.log(3)), (np.log(0.3), np.log(2.5))],
        method="L-BFGS-B",
    )
    c, p = np.exp(result.x)
    k = len(t) / omori_integral(0, observation_end, c, p)
    expected = k * omori_integral(observation_end, observation_end + forecast_days, c, p)
    return {
        "available": bool(result.success),
        "k": float(k),
        "c_days": float(c),
        "p": float(p),
        "candidate_events": len(t),
        "observation_days": observation_end,
        "horizon_days": forecast_days,
        "expected_count": float(expected),
        "probability": float(occurrence_probability(expected)),
        "limitations": "Single-parent temporal Omori fit. Candidate association is a radius/time heuristic. No secondary triggering, spatial kernel, parameter uncertainty or ETAS claim.",
    }


def count_log_likelihood(observed, expected):
    return float(poisson.logpmf(observed, np.clip(expected, 1e-9, None)).mean())
