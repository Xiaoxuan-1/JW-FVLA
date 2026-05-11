#!/usr/bin/env bash
set -euo pipefail

# Run control-agent loop using deployed swift service.
# Assumes start_swift_deploy.sh is already running.

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
JW_ENV="${JW_FVLA_ENV:-JW-FVLA}"
API_BASE="${JW_FVLA_API_BASE:-http://127.0.0.1:8000/v1}"
MODEL_NAME="${JW_FVLA_SERVED_MODEL_NAME:-jw-fvla-qwen3.5-9b}"
INPUT_JSONL="${1:-/data/shaomf/JW-FVLA/dataset/solar_flare_dataset_png_Lat60_Lon60_Th1000_C1.0_1hr_val.jsonl}"
MAX_SAMPLES="${MAX_SAMPLES:-2}"
LOGS_DIR="${ROOT_DIR}/logs"
REPORT_PATH="${ROOT_DIR}/demo/demo_report.md"

export JW_FVLA_PREDICTOR_MODE=external_cmd
export JW_FVLA_PREDICT_CMD="conda run -n ${JW_ENV} python ${ROOT_DIR}/scripts/swift_predict_wrapper.py --api-base ${API_BASE} --model ${MODEL_NAME} --timeout 300 --strict-binary"

python "${ROOT_DIR}/scripts/run_min_loop.py" \
  --input "${INPUT_JSONL}" \
  --logs-dir "${LOGS_DIR}" \
  --max-samples "${MAX_SAMPLES}"

python "${ROOT_DIR}/scripts/replay_day.py" \
  --logs-dir "${LOGS_DIR}" \
  --report "${REPORT_PATH}"

echo "[done] report=${REPORT_PATH}"

