#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
JW_ENV="${JW_FVLA_ENV:-JW-FVLA}"
LOG_LEVEL="${JW_FVLA_LOG_LEVEL:-INFO}"
CONDA_BIN="${CONDA_BIN:-/opt/anaconda3/bin/conda}"

if [[ ! -x "${CONDA_BIN}" ]]; then
  CANDIDATE="$(command -v conda || true)"
  if [[ -n "${CANDIDATE}" ]]; then
    CONDA_BIN="${CANDIDATE}"
  fi
fi

if [[ ! -x "${CONDA_BIN}" ]]; then
  echo "[daemon][error] conda not found. tried CONDA_BIN=${CONDA_BIN}"
  exit 127
fi

echo "[daemon] env=${JW_ENV} log_level=${LOG_LEVEL} root=${ROOT_DIR} conda_bin=${CONDA_BIN}"
exec "${CONDA_BIN}" run --no-capture-output -n "${JW_ENV}" python "${ROOT_DIR}/scripts/run_daemon_loop.py" --log-level "${LOG_LEVEL}"
