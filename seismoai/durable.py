"""Durable same-filesystem commits: failed writes never replace the previous artifact."""

import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def atomic_path(destination, replace=True):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(
        prefix="." + destination.name + "-", suffix=".partial", dir=destination.parent
    )
    os.close(fd)
    temporary = Path(name)
    try:
        yield temporary
        with temporary.open("rb") as handle:
            os.fsync(handle.fileno())
        if replace:
            os.replace(temporary, destination)
        else:
            os.link(temporary, destination)  # Atomic create, fails if an immutable target already exists.
            temporary.unlink()
        descriptor = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(path, value, replace=True):
    serialized = json.dumps(value, indent=2, allow_nan=False, default=str)
    with atomic_path(path, replace=replace) as temporary:
        temporary.write_text(serialized)


def save_torch(path, value):
    import torch

    with atomic_path(path) as temporary:
        torch.save(value, temporary)


def save_joblib(path, value):
    import joblib

    with atomic_path(path) as temporary:
        joblib.dump(value, temporary, compress=3)
