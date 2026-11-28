# Reproduce inputs and experiments

Source control contains code, pinned dependencies, configuration, provenance and documentation. Raw/processed catalogs, SQLite, trained binaries, archives and private run state remain local and are excluded. Restoring the original hash-matched local inputs is the only way to audit the exact saved historical experiment; downloading current revised records is not guaranteed to reproduce historical metrics.

These are **instructions for a future fresh workspace**, not commands executed during GitHub preparation. Use a separate clone/database to preserve the laptop's corrected reference, active pointer and issued forecasts. Install with README first. Never train to reconstruct an already valid local artifact.

## Bounded regional acquisition

```bash
# Existing implementation: initializes SQLite and preserves raw-response hashes.
.venv/bin/python -m seismoai.cli init
.venv/bin/python -m seismoai.cli sync --start 2010-01-01 --end 2020-01-01
# Reference geological adapters reuse matching valid local downloads:
.venv/bin/python scripts/acquire_geology.py
.venv/bin/python scripts/acquire_global_layers.py
# Optional separate European modeled top edges:
# .venv/bin/python scripts/acquire_efsm20.py
```

The bounded dates above demonstrate acquisition; they are **not** the original reference training contract. Regional settings are in `configs/lightweight.json`. USGS may revise preferred solutions; acquisition/receipt time is not historical publication time. Keep generated `data/manifests/` with each input. `global-history --start 1970 --max-records 30000` uses the existing fixed-end, per-invocation budgeted resumable plan; it does not accept a new end via CLI. See [GLOBAL_UPGRADE.md](GLOBAL_UPGRADE.md) before any large acquisition. Do not redownload valid partitions. `scripts/acquire_npp_benchmark.py` is a separate optional benchmark, not Philippine monitoring.

## Training only when deliberately requested

```bash
# Fresh isolated research workspace; fit on training, calibrate on validation only.
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
SEISMOAI_AS_OF=2020-01-01T00:00:00Z .venv/bin/python -m seismoai.cli features
.venv/bin/python -m seismoai.cli train --mode ml
# For an interrupted new-format run, same original feature/config identities:
# .venv/bin/python -m seismoai.cli train --mode ml --resume --version RUN_VERSION
```

The explicit feature cutoff above matches the bounded acquisition end, so the demonstration does not treat unacquired later years as observed zero-event history. It is a new demonstration, not reconstruction of the saved reference or evidence of forecasting skill. Use the actual intended protocol, source cutoff and sufficient history before interpreting results. `--mode baseline`, `--mode dl` and `--mode all` are implemented alternatives, not required installation steps. Main training can select/activate a local run; it is not a read-only audit. Do not run it in the existing reference workspace for publication. Neural epochs/batches and scientific dates are in the config; no simultaneous training/build/browser jobs. Valid resumable stages require matching hashes; legacy partial research experiments may not support automatic resumption.

With the original completed V2 artifacts present, `scripts/audit_nextgen.py` reproduces saved reference inference without refitting. Preserve run `v2-20261126T101650-9d6f32`; no upgraded candidate beat the corrected RF. Frozen aftershock/competition protocols and their reporting-gap caveat are described in [NEXTGEN_AUDIT.md](NEXTGEN_AUDIT.md) and [EXPERIMENTS.md](../EXPERIMENTS.md). Do not alter issued windows or reuse the inspected final test for tuning. No models, downloads, issues or promotions were created for this publication task.
