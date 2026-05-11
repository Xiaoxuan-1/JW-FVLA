set -euo pipefail

IMAGE_FACTOR=4 MAX_PIXELS=52112 NPROC_PER_NODE=1 MASTER_PORT="${MASTER_PORT:-29561}" CUDA_VISIBLE_DEVICES=3 \
swift infer \
    --adapters /data/shaomf/JW-FVLA/output/Qwen3.5-9B/v0-20260411-123941/checkpoint-600 \
    --infer_backend transformers \
    --enable_thinking false \
    --temperature 0 \
    --val_dataset /data/shaomf/JW-FVLA/dataset/solar_flare_dataset_png_Lat60_Lon60_Th1000_C1.0_1hr_val.jsonl \
    --max_length 3600 \
    --max_new_tokens 128 \
    --max_batch_size 1 \
    --result_path /data/shaomf/JW-FVLA/test/v1_infer_qwen3.5-9B_600.jsonl
