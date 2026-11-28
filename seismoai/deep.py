"""Small CPU-compatible sequence experiments. Only aggregate catalog features are used."""

import copy
import hashlib
import pickle
import shutil
import time

import numpy as np
import torch
from sklearn.preprocessing import StandardScaler
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from .config import ROOT
from .durable import atomic_path, save_torch
from .features import FEATURES
from .resources import check


class SequenceNetwork(nn.Module):
    def __init__(self, features, hidden=16, kind="gru"):
        super().__init__()
        self.kind = kind
        if kind in ("gru", "lstm"):
            self.encoder = (nn.GRU if kind == "gru" else nn.LSTM)(features, hidden, batch_first=True)
        elif kind == "tcn":
            self.encoder = nn.Sequential(
                nn.Conv1d(features, hidden, 3, padding=0),
                nn.ReLU(),
                nn.Conv1d(hidden, hidden, 3, dilation=2, padding=0),
                nn.ReLU(),
            )
        elif kind == "transformer":
            self.projection = nn.Linear(features, hidden)
            self.encoder = nn.TransformerEncoder(
                nn.TransformerEncoderLayer(hidden, 2, hidden * 2, dropout=0.1, batch_first=True), 1
            )
        else:
            raise ValueError("Unknown sequence architecture")
        self.head = nn.Linear(hidden, 1)

    def forward(self, x):
        if self.kind in ("gru", "lstm"):
            values, _ = self.encoder(x)
            last = values[:, -1]
        elif self.kind == "tcn":
            # All supplied windows end before issuance; causal left padding for each convolution.
            x = torch.nn.functional.pad(x.transpose(1, 2), (2, 0))
            x = self.encoder[1](self.encoder[0](x))
            x = torch.nn.functional.pad(x, (4, 0))
            last = self.encoder[3](self.encoder[2](x))[:, :, -1]
        else:
            positions = torch.arange(x.shape[1], device=x.device).float()[None, :, None]
            x = self.projection(x)
            # Bounded sinusoidal positional embedding and a strict temporal mask.
            x = x + torch.sin(
                positions
                / torch.exp(
                    torch.arange(x.shape[2], device=x.device).float()[None, None, :] / x.shape[2] * 9.21
                )
            )
            mask = torch.triu(
                torch.full((x.shape[1], x.shape[1]), float("-inf"), device=x.device), diagonal=1
            )
            last = self.encoder(x, mask=mask)[:, -1]
        return self.head(last).squeeze(-1)


def sequence_arrays(samples, scaler, length):
    result = np.zeros((len(samples), length, len(FEATURES)), dtype=np.float32)
    samples = samples.reset_index(drop=True)
    for _, group in samples.groupby("cell_id", sort=False):
        values = scaler.transform(group[FEATURES]).astype(np.float32)
        for position, row_index in enumerate(group.index):
            sequence = values[max(0, position - length + 1) : position + 1]
            result[row_index, -len(sequence) :] = sequence
    return result


def train_sequence(samples, train, calibration, config, kind, path, resume=False):
    started = time.perf_counter()
    torch.set_num_threads(config["threads"])
    torch.manual_seed(config["seed"])
    np.random.seed(config["seed"])
    scaler = StandardScaler().fit(train[FEATURES])
    x = sequence_arrays(samples, scaler, config["sequence_length"])
    train_mask = samples.issuance.isin(train.issuance.unique()).values
    cal_mask = samples.issuance.isin(calibration.issuance.unique()).values
    device = torch.device("cpu")  # Lightweight profile is deliberately CPU-only.
    network = SequenceNetwork(len(FEATURES), config["hidden_size"], kind).to(device)
    optimizer = torch.optim.AdamW(network.parameters(), lr=0.003, weight_decay=0.01)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=2, factor=0.5)
    y = samples.target.to_numpy(dtype=np.float32)
    generator = torch.Generator().manual_seed(config["seed"])
    loader = DataLoader(
        TensorDataset(torch.from_numpy(x[train_mask]), torch.from_numpy(y[train_mask])),
        batch_size=config["batch_size"],
        shuffle=True,
        generator=generator,
    )
    loss_fn = nn.BCEWithLogitsLoss()
    best, best_loss, patience = None, float("inf"), 0
    curves = []
    checkpoint_path = path.with_suffix(".checkpoint.pt")
    identity = hashlib.sha256(
        x[train_mask | cal_mask].tobytes()
        + y[train_mask | cal_mask].tobytes()
        + train_mask.tobytes()
        + cal_mask.tobytes()
        + str((kind, config["hidden_size"], config["batch_size"], config["sequence_length"])).encode()
    ).hexdigest()
    first_epoch = 0
    elapsed_before, recovered_previous = 0.0, False
    previous_path = path.with_suffix(".previous.pt")
    if resume and checkpoint_path.exists():
        try:
            checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
        except (
            OSError,
            RuntimeError,
            EOFError,
            pickle.UnpicklingError,
            IndexError,
            KeyError,
            ValueError,
            TypeError,
        ):
            if not previous_path.exists():
                raise ValueError(
                    "Checkpoint is unreadable and no previous epoch is available; preserve artifacts and restart this model only"
                ) from None
            checkpoint = torch.load(previous_path, map_location="cpu", weights_only=True)
            recovered_previous = True
        if checkpoint.get("identity") != identity:
            raise ValueError(
                "Checkpoint identity mismatch or legacy checkpoint: retain it and start a new run"
            )
        network.load_state_dict(checkpoint["model_state"])
        optimizer.load_state_dict(checkpoint["optimizer_state"])
        scheduler.load_state_dict(checkpoint["scheduler_state"])
        generator.set_state(checkpoint["loader_rng"])
        torch.set_rng_state(checkpoint["torch_rng"])
        best, best_loss, patience = checkpoint["best_state"], checkpoint["best_loss"], checkpoint["patience"]
        curves, first_epoch = checkpoint["curves"], checkpoint["epoch"] + 1
        elapsed_before = checkpoint.get("elapsed_seconds", 0.0)
    for epoch in range(first_epoch, config["epochs"]):
        check()
        if patience >= 4:
            break
        network.train()
        total = 0.0
        for xb, yb in loader:
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(network(xb.to(device)), yb.to(device))
            loss.backward()
            nn.utils.clip_grad_norm_(network.parameters(), 1)
            optimizer.step()
            total += loss.item() * len(xb)
        network.eval()
        with torch.no_grad():
            val_loss = float(
                loss_fn(network(torch.from_numpy(x[cal_mask])), torch.from_numpy(y[cal_mask])).item()
            )
        scheduler.step(val_loss)
        curves.append(
            {
                "epoch": epoch + 1,
                "training_loss": float(total / train_mask.sum()),
                "validation_loss": val_loss,
            }
        )
        print(
            f"{kind} epoch {epoch + 1}: train={curves[-1]['training_loss']:.4f} validation={val_loss:.4f}",
            flush=True,
        )
        if val_loss < best_loss - 0.0001:
            best, best_loss, patience = copy.deepcopy(network.state_dict()), val_loss, 0
        else:
            patience += 1
        if checkpoint_path.exists() and not recovered_previous:
            with atomic_path(previous_path) as temporary:
                shutil.copyfile(checkpoint_path, temporary)
        recovered_previous = False
        save_torch(
            checkpoint_path,
            {
                "identity": identity,
                "epoch": epoch,
                "model_state": network.state_dict(),
                "optimizer_state": optimizer.state_dict(),
                "scheduler_state": scheduler.state_dict(),
                "kind": kind,
                "best_state": best,
                "best_loss": best_loss,
                "patience": patience,
                "curves": curves,
                "loader_rng": generator.get_state(),
                "torch_rng": torch.get_rng_state(),
                "elapsed_seconds": elapsed_before + time.perf_counter() - started,
            },
        )
        if patience >= 4:
            break
    if best is None:
        raise ValueError("No completed training epoch")
    network.load_state_dict(best)
    network.eval()
    save_torch(
        path,
        {
            "model_state": best,
            "kind": kind,
            "features": len(FEATURES),
            "hidden": config["hidden_size"],
            "sequence_length": config["sequence_length"],
        },
    )
    probabilities = predict_sequence(network, x)
    return (
        {
            "scaler": scaler,
            "kind": kind,
            "path": str(path.relative_to(ROOT)),
            "sequence_length": config["sequence_length"],
        },
        probabilities,
        {
            "epochs_completed": len(curves),
            "curves": curves,
            "seconds": elapsed_before + time.perf_counter() - started,
            "resumed_from_epoch": first_epoch,
            "device": str(device),
            "parameters": sum(p.numel() for p in network.parameters()),
        },
    )


def predict_sequence(network, x):
    values = []
    with torch.no_grad():
        for start in range(0, len(x), 1024):
            values.append(torch.sigmoid(network(torch.from_numpy(x[start : start + 1024]))).numpy())
    return np.concatenate(values)


def load_predict(spec, samples):
    checkpoint = torch.load(ROOT / spec["path"], map_location="cpu", weights_only=True)
    network = SequenceNetwork(checkpoint["features"], checkpoint["hidden"], checkpoint["kind"])
    network.load_state_dict(checkpoint["model_state"])
    network.eval()
    return predict_sequence(network, sequence_arrays(samples, spec["scaler"], spec["sequence_length"]))
