#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_CACHE_DIR="${UV_CACHE_DIR:-$PWD/.cache/uv}"
if ! command -v uv >/dev/null; then
  echo 'Install uv from https://docs.astral.sh/uv/ then run make setup.' >&2
  exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  uv venv --python "${SEISMOAI_PYTHON:-3.13}" .venv
fi
uv pip install --python .venv/bin/python --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match -r requirements.lock -r requirements-geology.lock
npm ci --prefix apps/web --cache "${npm_config_cache:-$PWD/.cache/npm}"
.venv/bin/alembic upgrade head
.venv/bin/python -m seismoai.cli init
printf 'Setup complete. Run make bootstrap to acquire real data and train, then make dev.\n'
