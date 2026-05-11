#!/usr/bin/env bash
set -euo pipefail

# Start JW-FVLA model service via swift deploy in JW-FVLA env.
# Run this in a dedicated terminal and keep it alive.

JW_ENV="${JW_FVLA_ENV:-JW-FVLA}"
HOST="${JW_FVLA_DEPLOY_HOST:-127.0.0.1}"
PORT="${JW_FVLA_DEPLOY_PORT:-8000}"
MODEL="${JW_FVLA_BASE_MODEL:-Qwen/Qwen3.5-9B}"
CHECKPOINT="${JW_FVLA_CHECKPOINT:-/data/shaomf/JW-FVLA/output/Qwen3.5-9B/v0-20260411-123941/checkpoint-340/}"
SERVED_MODEL_NAME="${JW_FVLA_SERVED_MODEL_NAME:-jw-fvla-qwen3.5-9b}"
CUDA_DEVICES="${CUDA_VISIBLE_DEVICES:-0}"
INFER_BACKEND="${JW_FVLA_DEPLOY_BACKEND:-transformers}"
CONDA_BIN="${CONDA_BIN:-/opt/anaconda3/bin/conda}"

if [[ ! -x "${CONDA_BIN}" ]]; then
  CANDIDATE="$(command -v conda || true)"
  if [[ -n "${CANDIDATE}" ]]; then
    CONDA_BIN="${CANDIDATE}"
  fi
fi

if [[ ! -x "${CONDA_BIN}" ]]; then
  echo "[deploy][error] conda not found. tried CONDA_BIN=${CONDA_BIN}"
  exit 127
fi

echo "[deploy] env=${JW_ENV}"
echo "[deploy] host=${HOST} port=${PORT}"
echo "[deploy] model=${MODEL}"
echo "[deploy] adapters=${CHECKPOINT}"
echo "[deploy] infer_backend=${INFER_BACKEND}"
echo "[deploy] conda_bin=${CONDA_BIN}"

exec "${CONDA_BIN}" run --no-capture-output -n "${JW_ENV}" env \
  IMAGE_FACTOR=4 \
  MAX_PIXELS=52112 \
  CUDA_VISIBLE_DEVICES="${CUDA_DEVICES}" \
  swift deploy \
    --model "${MODEL}" \
    --adapters "${CHECKPOINT}" \
    --infer_backend "${INFER_BACKEND}" \
    --enable_thinking false \
    --max_length 3600 \
    --max_batch_size 1 \
    --temperature 0 \
    --logprobs true \
    --host "${HOST}" \
    --port "${PORT}" \
    --served_model_name "${SERVED_MODEL_NAME}"

