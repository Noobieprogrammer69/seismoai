"""Bounded regional ETAS variant with finite-domain likelihood and branching simulation.

Fixed empirical cell background, isotropic Gaussian spatial triggering, truncated
normalized Omori temporal kernel and independent truncated GR marks. This is an
explicit restricted ETAS model, not the complete EarthquakeNPP/ETH implementation.
All offspring generations are simulated. Coordinates use Lambert equal-area km.
"""

import time

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import ndtr

from .features import cells

RADIUS = 6371.0088
MEMORY_DAYS = 365.0


def project(longitude, latitude, reference_latitude):
    cosine = np.cos(np.deg2rad(reference_latitude))
    return np.column_stack(
        (RADIUS * cosine * np.deg2rad(longitude), RADIUS * np.sin(np.deg2rad(latitude)) / cosine)
    )


def unproject(xy, reference_latitude):
    cosine = np.cos(np.deg2rad(reference_latitude))
    return np.column_stack(
        (
            np.rad2deg(xy[:, 0] / RADIUS / cosine),
            np.rad2deg(np.arcsin(np.clip(xy[:, 1] * cosine / RADIUS, -1, 1))),
        )
    )


def temporal_cdf(age, c, p):
    value = 1 - (c / (np.clip(age, 0, MEMORY_DAYS) + c)) ** (p - 1)
    return value / (1 - (c / (MEMORY_DAYS + c)) ** (p - 1))


def temporal_density(age, c, p):
    age = np.asarray(age)
    norm = 1 - (c / (MEMORY_DAYS + c)) ** (p - 1)
    return np.where(
        (age > 0) & (age <= MEMORY_DAYS), (p - 1) * c ** (p - 1) / (np.maximum(age, 0) + c) ** p / norm, 0
    )


def temporal_inverse(probability, c, p):
    norm = 1 - (c / (MEMORY_DAYS + c)) ** (p - 1)
    return c * ((1 - np.asarray(probability) * norm) ** (-1 / (p - 1)) - 1)


def spatial_mass(xy, rectangle, sigma):
    lo, hi = np.asarray(rectangle)
    return np.prod(ndtr((hi - xy) / sigma) - ndtr((lo - xy) / sigma), axis=1)


def prepare(frame, config):
    w, s, e, n = config["bounds"]
    return frame[
        (frame.longitude >= w)
        & (frame.longitude < e)
        & (frame.latitude >= s)
        & (frame.latitude < n)
        & (frame.magnitude >= config["threshold"])
    ].sort_values(["time", "id"])


def fit(frame, config, start, end, max_pairs=4_000_000, maxiter=70):
    """Fit conditional point-process likelihood on [start,end); no later events read."""
    tick = time.perf_counter()
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    if start >= end:
        raise ValueError("ETAS training interval is empty")
    history = prepare(frame, config)
    history = history[(history.time < end) & (history.time >= start - pd.Timedelta(days=MEMORY_DAYS))]
    t = (history.time - start).dt.total_seconds().to_numpy() / 86400
    target_indices = np.where(t >= 0)[0]
    if len(target_indices) < 100:
        raise ValueError("ETAS requires at least 100 training events")
    T = (end - start).total_seconds() / 86400
    grid = cells(config)
    ref = (config["bounds"][1] + config["bounds"][3]) / 2
    xy = project(history.longitude.values, history.latitude.values, ref)
    rectangles = [
        project(np.array([g["bounds"][0], g["bounds"][2]]), np.array([g["bounds"][1], g["bounds"][3]]), ref)
        for g in grid
    ]
    areas = np.array([np.prod(r[1] - r[0]) for r in rectangles])
    cell_index = np.minimum(
        ((history.latitude.values - config["bounds"][1]) / config["cell_degrees"]).astype(int),
        max(g["row"] for g in grid),
    ) * (max(g["col"] for g in grid) + 1) + (
        (history.longitude.values - config["bounds"][0]) / config["cell_degrees"]
    ).astype(int)
    frequencies = np.bincount(cell_index[target_indices], minlength=len(grid)) + 0.5
    frequencies /= frequencies.sum()
    background = frequencies[cell_index[target_indices]] / areas[cell_index[target_indices]]
    target, parent = [], []
    pair_count = 0
    for k, i in enumerate(target_indices):
        lo, hi = np.searchsorted(t, [t[i] - MEMORY_DAYS, t[i]], side="left")
        pair_count += hi - lo
        if pair_count > max_pairs:
            raise ValueError("ETAS pair budget exceeded; shorten the declared training interval")
        target.extend([k] * (hi - lo))
        parent.extend(range(lo, hi))
    target, parent = np.asarray(target, dtype=np.int32), np.asarray(parent, dtype=np.int32)
    dt = t[target_indices[target]] - t[parent]
    d2 = np.sum((xy[target_indices[target]] - xy[parent]) ** 2, axis=1)
    excess = history.magnitude.to_numpy() - config["threshold"]
    # Continuous exponential-mark MLE; mixed catalog magnitude scales remain a limitation.
    beta = 1 / max(float(excess[target_indices].mean()), 0.1)
    rectangle = project(
        np.array([config["bounds"][0], config["bounds"][2]]),
        np.array([config["bounds"][1], config["bounds"][3]]),
        ref,
    )

    def unpack(theta):
        mu, branching, fraction, c, p, sigma = theta
        alpha = fraction * beta
        productivity = branching * (beta - alpha) / beta * np.exp(alpha * excess)
        return mu, productivity, c, p, sigma

    def objective(theta):
        mu, productivity, c, p, sigma = unpack(theta)
        weights = (
            productivity[parent]
            * temporal_density(dt, c, p)
            * np.exp(-d2 / (2 * sigma**2))
            / (2 * np.pi * sigma**2)
        )
        intensity = mu * background + np.bincount(target, weights=weights, minlength=len(target_indices))
        integral = mu * T + np.sum(
            productivity
            * (temporal_cdf(T - t, c, p) - temporal_cdf(-t, c, p))
            * spatial_mass(xy, rectangle, sigma)
        )
        return float(integral - np.log(np.maximum(intensity, 1e-300)).sum())

    rate = len(target_indices) / T
    bounds = [(0.001, rate * 2), (0.01, 0.9), (0.05, 0.9), (0.001, 3), (1.01, 2.5), (3, 300)]
    fits = [
        minimize(
            objective,
            [rate * (1 - n), n, 0.5, 0.05, 1.3, 30],
            method="L-BFGS-B",
            bounds=bounds,
            options={"maxiter": maxiter, "ftol": 1e-8},
        )
        for n in (0.3, 0.7)
    ]
    result = min(fits, key=lambda r: r.fun)
    mu, branching, fraction, c, p, sigma = result.x
    return {
        "kind": "regional_etas_gaussian_v1",
        "config": config,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "parameters": {
            "mu": float(mu),
            "branching": float(branching),
            "alpha": float(fraction * beta),
            "beta": beta,
            "c": float(c),
            "p": float(p),
            "sigma_km": float(sigma),
        },
        "reference_latitude": ref,
        "rectangle": rectangle.tolist(),
        "background_probabilities": frequencies.tolist(),
        "cell_rectangles": [r.tolist() for r in rectangles],
        "fit": {
            "converged": bool(result.success),
            "message": str(result.message),
            "negative_log_likelihood": float(result.fun),
            "events": len(target_indices),
            "pairs": int(pair_count),
            "seconds": time.perf_counter() - tick,
            "starts": [{"converged": bool(r.success), "nll": float(r.fun)} for r in fits],
        },
        "limitations": [
            "Fixed empirical cell background estimated from training, not jointly optimized",
            "Isotropic Gaussian spatial kernel; no fault geometry or anisotropy",
            "365-day temporal truncation and absorbing spatial boundary; external parents omitted",
            "Conditional simulations exclude parameter and catalog uncertainty",
            "Independent GR marks truncated at M9.5; mixed magnitude scales",
            "Regional completeness is not established",
        ],
    }


def simulate(spec, frame, cutoff, horizon_days, repeats=128, seed=42, max_events=20000):
    """Return independent conditional future catalogs [cutoff,cutoff+horizon).

    The queue includes every simulated child as a parent. Budget overflow raises;
    a silently truncated catalog would bias probabilities downwards.
    """
    if repeats < 2 or horizon_days <= 0 or horizon_days > 100:
        raise ValueError("Simulation requires 2+ catalogs and a horizon in (0,100] days")
    cutoff = pd.Timestamp(cutoff)
    history = prepare(frame, spec["config"])
    history = history[(history.time < cutoff) & (history.time >= cutoff - pd.Timedelta(days=MEMORY_DAYS))]
    t = (history.time - cutoff).dt.total_seconds().to_numpy() / 86400
    xy = project(history.longitude.values, history.latitude.values, spec["reference_latitude"])
    p = spec["parameters"]
    alpha, beta = p["alpha"], p["beta"]
    k = p["branching"] * (beta - alpha) / beta
    rectangle = np.array(spec["rectangle"])
    rng = np.random.default_rng(seed)

    def marks(n):
        limit = 9.5 - spec["config"]["threshold"]
        return spec["config"]["threshold"] - np.log1p(-rng.random(n) * (1 - np.exp(-beta * limit))) / beta

    catalogs = []
    for _ in range(repeats):
        size = rng.poisson(p["mu"] * horizon_days)
        indexes = rng.choice(len(spec["cell_rectangles"]), size=size, p=spec["background_probabilities"])
        rects = np.asarray(spec["cell_rectangles"])[indexes]
        positions = rects[:, 0] + rng.random((size, 2)) * (rects[:, 1] - rects[:, 0])
        initial = np.column_stack((rng.uniform(0, horizon_days, size), positions, marks(size)))
        events = [initial]
        queue = np.vstack((np.column_stack((t, xy, history.magnitude.values)), initial))
        total = size
        while len(queue):
            low = temporal_cdf(np.maximum(0, -queue[:, 0]), p["c"], p["p"])
            high = temporal_cdf(horizon_days - queue[:, 0], p["c"], p["p"])
            numbers = rng.poisson(
                np.maximum(0, k * np.exp(alpha * (queue[:, 3] - spec["config"]["threshold"])) * (high - low))
            )
            n = int(numbers.sum())
            if total + n > max_events:
                raise ValueError("ETAS catalog budget exceeded; no truncated forecast emitted")
            parents = np.repeat(queue, numbers, axis=0)
            probabilities = rng.uniform(np.repeat(low, numbers), np.repeat(high, numbers))
            child_t = parents[:, 0] + temporal_inverse(probabilities, p["c"], p["p"])
            child_xy = rng.normal(parents[:, 1:3], p["sigma_km"], (n, 2))
            child_m = marks(n)
            inside = ((child_xy >= rectangle[0]) & (child_xy < rectangle[1])).all(axis=1)
            queue = np.column_stack((child_t, child_xy, child_m))[inside]
            total += len(queue)
            events.append(queue)
        a = np.vstack(events)
        geographic = unproject(a[:, 1:3], spec["reference_latitude"])
        catalogs.append(np.column_stack((a[:, 0], geographic, a[:, 3])))
    return catalogs


def summarize(catalogs, config, start_days=0, horizon_days=7, threshold=None):
    threshold = config["threshold"] if threshold is None else threshold
    grid = cells(config)
    counts = np.zeros((len(catalogs), len(grid)), dtype=np.int32)
    for j, a in enumerate(catalogs):
        a = a[(a[:, 0] >= start_days) & (a[:, 0] < start_days + horizon_days) & (a[:, 3] >= threshold)]
        for i, cell in enumerate(grid):
            w, s, e, n = cell["bounds"]
            counts[j, i] = ((a[:, 1] >= w) & (a[:, 1] < e) & (a[:, 2] >= s) & (a[:, 2] < n)).sum()
    return {
        "probability": (counts > 0).mean(axis=0),
        "expected_count": counts.mean(axis=0),
        "count_interval95": np.quantile(counts, [0.025, 0.975], axis=0).T,
        "regional_probability": float((counts.sum(axis=1) > 0).mean()),
        "regional_expected_count": float(counts.sum(axis=1).mean()),
        "counts": counts,
    }
