#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
JW_ENV="${JW_FVLA_ENV:-JW-FVLA}"
LOG_LEVEL="${JW_FVLA_LOG_LEVEL:-INFO}"

echo "[force-hourly] env=${JW_ENV} log_level=${LOG_LEVEL} root=${ROOT_DIR}"
exec conda run --no-capture-output -n "${JW_ENV}" \
  python "${ROOT_DIR}/scripts/run_force_hourly_batch.py" --log-level "${LOG_LEVEL}"
