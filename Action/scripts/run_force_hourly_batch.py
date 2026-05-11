from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ACTION_ROOT = os.path.dirname(CURRENT_DIR)
if ACTION_ROOT not in sys.path:
    sys.path.insert(0, ACTION_ROOT)

from agent.config import load_config
from agent.daemon_loop import FvlaDaemon


def _resolve_runtime_data_dir(action_root: str, configured: str) -> str:
    if os.path.isabs(configured):
        return configured
    return os.path.normpath(os.path.join(action_root, configured))


def _summary_path(runtime_data_dir: str, ts: datetime) -> str:
    return os.path.join(
        runtime_data_dir,
        ts.strftime("%Y-%m-%d"),
        ts.strftime("%H"),
        "sources",
        "hourly_summary.json",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Force-run one hourly batch immediately.")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )

    now_utc = datetime.now(timezone.utc)
    cfg = load_config()
    daemon = FvlaDaemon(config=cfg, action_root=ACTION_ROOT)
    daemon.run_hourly_batch(now_utc)

    runtime_data_dir = _resolve_runtime_data_dir(ACTION_ROOT, cfg.runtime_data_dir)
    summary_file = _summary_path(runtime_data_dir, now_utc)
    print(f"[force-hourly] summary_file={summary_file}")
    if not os.path.isfile(summary_file):
        print("[force-hourly] summary_missing=true")
        return

    try:
        with open(summary_file, "r", encoding="utf-8") as f:
            summary = json.load(f)
    except Exception as ex:
        print(f"[force-hourly] summary_read_error={ex}")
        return

    print(
        "[force-hourly] regions_total={regions_total} regions_filtered={regions_filtered} "
        "samples_ready={samples_ready}".format(
            regions_total=summary.get("regions_total"),
            regions_filtered=summary.get("regions_filtered"),
            samples_ready=summary.get("samples_ready"),
        )
    )
    print(f"[force-hourly] filtered_region_ids={summary.get('filtered_region_ids', [])}")
    print(f"[force-hourly] sample_region_ids={summary.get('sample_region_ids', [])}")
    errors = summary.get("errors", [])
    if errors:
        print(f"[force-hourly] errors_count={len(errors)}")
        for e in errors:
            print(f"[force-hourly] error={e}")
    else:
        print("[force-hourly] errors_count=0")


if __name__ == "__main__":
    main()
