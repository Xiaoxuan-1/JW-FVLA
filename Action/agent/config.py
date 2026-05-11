from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class AgentConfig:
    checkpoint_path: str
    logs_dir: str
    predictor_mode: str
    default_prob: float
    min_exposure_ms: int
    max_exposure_ms: int
    min_fps: int
    max_fps: int
    runtime_data_dir: str
    daemon_tick_seconds: int
    daemon_goes_interval_seconds: int
    goes_near_c_threshold: float
    goes_rise_ratio: float
    goes_required_rises: int
    goes_cooldown_minutes: int
    max_regions_per_hour: int
    hmi_frames_per_region: int
    hmi_lookback_image_count: int
    hmi_max_scan_days: int
    hmi_crop_size: int
    jwfvla_api_base: str
    jwfvla_model: str
    jwfvla_timeout_seconds: int
    dashscope_api_key: str
    dashscope_base_url: str
    dashscope_model: str
    truth_min_class: str
    truth_horizon_hours: int


def load_config() -> AgentConfig:
    return AgentConfig(
        checkpoint_path=os.getenv(
            "JW_FVLA_CHECKPOINT",
            "/data/shaomf/JW-FVLA/output/Qwen3.5-9B/v0-20260411-123941/checkpoint-340/",
        ),
        logs_dir=os.getenv("JW_FVLA_ACTION_LOG_DIR", "./logs"),
        predictor_mode=os.getenv("JW_FVLA_PREDICTOR_MODE", "input_prediction"),
        default_prob=float(os.getenv("JW_FVLA_DEFAULT_PROB", "0.5")),
        min_exposure_ms=int(os.getenv("JW_FVLA_MIN_EXPOSURE_MS", "5")),
        max_exposure_ms=int(os.getenv("JW_FVLA_MAX_EXPOSURE_MS", "5000")),
        min_fps=int(os.getenv("JW_FVLA_MIN_FPS", "1")),
        max_fps=int(os.getenv("JW_FVLA_MAX_FPS", "120")),
        runtime_data_dir=os.getenv("JW_FVLA_RUNTIME_DATA_DIR", "./data_runtime"),
        daemon_tick_seconds=int(os.getenv("JW_FVLA_DAEMON_TICK_SECONDS", "30")),
        daemon_goes_interval_seconds=int(os.getenv("JW_FVLA_GOES_INTERVAL_SECONDS", "60")),
        goes_near_c_threshold=float(os.getenv("JW_FVLA_GOES_NEAR_C_THRESHOLD", "1e-6")),
        goes_rise_ratio=float(os.getenv("JW_FVLA_GOES_RISE_RATIO", "0.30")),
        goes_required_rises=int(os.getenv("JW_FVLA_GOES_REQUIRED_RISES", "3")),
        goes_cooldown_minutes=int(os.getenv("JW_FVLA_GOES_COOLDOWN_MINUTES", "10")),
        max_regions_per_hour=int(os.getenv("JW_FVLA_MAX_REGIONS_PER_HOUR", "0")),
        hmi_frames_per_region=int(os.getenv("JW_FVLA_HMI_FRAMES_PER_REGION", "30")),
        hmi_lookback_image_count=int(os.getenv("JW_FVLA_HMI_LOOKBACK_IMAGE_COUNT", "30")),
        hmi_max_scan_days=int(os.getenv("JW_FVLA_HMI_MAX_SCAN_DAYS", "14")),
        hmi_crop_size=int(os.getenv("JW_FVLA_HMI_CROP_SIZE", "150")),
        jwfvla_api_base=os.getenv("JW_FVLA_API_BASE", "http://127.0.0.1:8000/v1"),
        jwfvla_model=os.getenv("JW_FVLA_SERVED_MODEL_NAME", "jw-fvla-qwen3.5-9b"),
        jwfvla_timeout_seconds=int(os.getenv("JW_FVLA_API_TIMEOUT_SECONDS", "300")),
        dashscope_api_key=os.getenv("DASHSCOPE_API_KEY", ""),
        dashscope_base_url=os.getenv(
            "DASHSCOPE_BASE_URL",
            "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        ),
        dashscope_model=os.getenv("DASHSCOPE_MODEL", "qwen-max"),
        truth_min_class=os.getenv("JW_FVLA_TRUTH_MIN_CLASS", "C1.0"),
        truth_horizon_hours=int(os.getenv("JW_FVLA_TRUTH_HORIZON_HOURS", "1")),
    )

