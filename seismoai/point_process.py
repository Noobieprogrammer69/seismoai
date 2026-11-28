"""Small recurrent marked point process; an original research baseline, not a paper replication.

GRU history state -> piecewise constant exponential intensity and categorical
spatial-cell density. Independent GR marks. Event likelihood includes integrated
intensity and right censoring. Fixed 365-day inference conditioning budget.
"""

import copy
import time

import numpy as np
import pandas as pd
import torch
from torch import nn

from .config import ROOT
from .etas import prepare
from .features import cells


class RecurrentPointProcess(nn.Module):
    def __init__(self, n_cells, hidden=12):
        super().__init__()
        self.encoder = nn.GRU(4, hidden, batch_first=True)
        self.rate = nn.Linear(hidden, 1)
        self.spatial = nn.Linear(hidden, n_cells)

    def forward(self, x, hidden=None):
        z, hidden = self.encoder(x, hidden)
        return torch.nn.functional.softplus(self.rate(z).squeeze(-1)) + 1e-5, self.spatial(z), hidden


def inputs(frame, config):
    w, s, e, n = config["bounds"]
    gaps = frame.time.diff().dt.total_seconds().fillna(0).values / 86400
    x = np.column_stack(
        (
            np.log1p(gaps),
            frame.magnitude.values - config["threshold"],
            (frame.longitude.values - w) / (e - w),
            (frame.latitude.values - s) / (n - s),
        )
    ).astype(np.float32)
    cols = int(np.ceil((e - w) / config["cell_degrees"]))
    indexes = ((frame.latitude.values - s) / config["cell_degrees"]).astype(int) * cols + (
        (frame.longitude.values - w) / config["cell_degrees"]
    ).astype(int)
    return x, gaps, indexes


def fit(frame, config, start, end, path, epochs=12):
    tick = time.perf_counter()
    torch.set_num_threads(config["threads"])
    torch.manual_seed(config["seed"])
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    frame = prepare(frame, config)
    frame = frame[(frame.time >= start) & (frame.time < end)]
    if len(frame) < 100:
        raise ValueError("Point-process training requires at least 100 events")
    x, gaps, indexes = inputs(frame, config)
    # Internal chronological early-stopping segment. External calibration/test remain unseen.
    boundary = int(len(frame) * 0.85)
    model = RecurrentPointProcess(len(cells(config)))
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.008, weight_decay=0.01)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=2)
    best, best_loss, curves, stale = None, float("inf"), [], 0
    for epoch in range(epochs):
        model.train()
        hidden, total = None, 0.0
        for i in range(0, boundary - 1, 128):
            stop = min(boundary - 1, i + 128)
            rate, spatial, hidden = model(torch.from_numpy(x[None, i:stop]), hidden)
            target_gap = torch.tensor(gaps[i + 1 : stop + 1], dtype=torch.float32)
            target_cell = torch.tensor(indexes[i + 1 : stop + 1], dtype=torch.long)
            event_loss = (rate[0] * target_gap - torch.log(rate[0])) + nn.functional.cross_entropy(
                spatial[0], target_cell, reduction="none"
            )
            loss = event_loss.mean()
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1)
            optimizer.step()
            hidden = hidden.detach()
            total += event_loss.sum().item()
        model.eval()
        with torch.no_grad():
            rate, spatial, _ = model(torch.from_numpy(x[None]))
            validation = (
                rate[0, boundary - 1 : -1] * torch.tensor(gaps[boundary:], dtype=torch.float32)
                - torch.log(rate[0, boundary - 1 : -1])
                + nn.functional.cross_entropy(
                    spatial[0, boundary - 1 : -1], torch.tensor(indexes[boundary:]), reduction="none"
                )
            ).sum()
            censor = (end - frame.time.iloc[-1]).total_seconds() / 86400
            val_loss = float((validation + rate[0, -1] * censor) / (len(frame) - boundary))
        scheduler.step(val_loss)
        curves.append(
            {
                "epoch": epoch + 1,
                "training_nll_per_event": total / (boundary - 1),
                "validation_nll_per_event": val_loss,
            }
        )
        if val_loss < best_loss - 1e-4:
            best, best_loss, stale = copy.deepcopy(model.state_dict()), val_loss, 0
        else:
            stale += 1
        if stale >= 4:
            break
    model.load_state_dict(best)
    model.eval()
    torch.save({"state": best, "n_cells": len(cells(config)), "hidden": 12, "config": config}, path)
    beta = 1 / max(float((frame.magnitude - config["threshold"]).mean()), 0.1)
    return {
        "kind": "gru_exponential_marked_point_process_v1",
        "path": str(path.relative_to(ROOT)),
        "config": config,
        "beta": beta,
        "training": {
            "events": len(frame),
            "start": str(start),
            "end": str(end),
            "epochs": len(curves),
            "curves": curves,
            "seconds": time.perf_counter() - tick,
            "parameters": sum(p.numel() for p in model.parameters()),
        },
        "limitations": [
            "Original lightweight baseline, not a reproduction of the five EarthquakeNPP architectures",
            "Piecewise constant intensity between events; categorical cell spatial density",
            "Independent GR magnitudes, no physical precursor inference",
            "365-day observed history at simulation; no parameter uncertainty",
            "Validation NLL includes right censoring; first training event conditions the process",
        ],
    }


def load(spec):
    checkpoint = torch.load(ROOT / spec["path"], map_location="cpu", weights_only=True)
    model = RecurrentPointProcess(checkpoint["n_cells"], checkpoint["hidden"])
    model.load_state_dict(checkpoint["state"])
    model.eval()
    return model


def simulate(spec, frame, cutoff, horizon_days, repeats=128, seed=42, max_events=20000):
    torch.set_num_threads(spec["config"]["threads"])
    model = load(spec)
    cutoff = pd.Timestamp(cutoff)
    history = prepare(frame, spec["config"])
    history = history[(history.time < cutoff) & (history.time >= cutoff - pd.Timedelta(days=365))]
    if history.empty:
        raise ValueError("NPP has no conditioning history")
    rng = np.random.default_rng(seed)
    x, _, _ = inputs(history, spec["config"])
    grid = cells(spec["config"])
    out = [[] for _ in range(repeats)]
    with torch.no_grad():
        rate, spatial, hidden = model(torch.from_numpy(x[None]))
        hidden = hidden.repeat(1, repeats, 1)
        rates = rate[0, -1].numpy().repeat(repeats)
        probs = spatial[0, -1].softmax(-1).numpy()[None].repeat(repeats, axis=0)
        elapsed = np.zeros(repeats)
        last_event = np.full(repeats, (history.time.iloc[-1] - cutoff).total_seconds() / 86400)
        active = np.ones(repeats, dtype=bool)
        for _ in range(max_events):
            elapsed += rng.exponential(1 / rates)
            active &= elapsed < horizon_days
            if not active.any():
                break
            choices = (rng.random(repeats)[:, None] > np.cumsum(probs, axis=1)).sum(axis=1)
            bounds = np.array([grid[min(i, len(grid) - 1)]["bounds"] for i in choices])
            lon = rng.uniform(bounds[:, 0], bounds[:, 2])
            # Uniform geographic-area sampling, rather than uniform latitude.
            lat = np.rad2deg(
                np.arcsin(rng.uniform(np.sin(np.deg2rad(bounds[:, 1])), np.sin(np.deg2rad(bounds[:, 3]))))
            )
            mag = (
                spec["config"]["threshold"]
                - np.log1p(
                    -rng.random(repeats) * (1 - np.exp(-spec["beta"] * (9.5 - spec["config"]["threshold"])))
                )
                / spec["beta"]
            )
            for j in np.flatnonzero(active):
                out[j].append([elapsed[j], lon[j], lat[j], mag[j]])
            w, s, e, n = spec["config"]["bounds"]
            new_x = np.column_stack(
                (
                    np.log1p(elapsed - last_event),
                    mag - spec["config"]["threshold"],
                    (lon - w) / (e - w),
                    (lat - s) / (n - s),
                )
            ).astype(np.float32)
            rate, spatial, hidden = model(torch.from_numpy(new_x[:, None]), hidden)
            rates = rate[:, 0].numpy()
            probs = spatial[:, 0].softmax(-1).numpy()
            last_event = elapsed.copy()
        else:
            raise ValueError("NPP simulation event budget exceeded")
    return [np.asarray(a).reshape(-1, 4) for a in out]
