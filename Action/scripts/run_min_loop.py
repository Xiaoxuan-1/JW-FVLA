from __future__ import annotations

import argparse
import json
import os
import sys


CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ACTION_ROOT = os.path.dirname(CURRENT_DIR)
if ACTION_ROOT not in sys.path:
    sys.path.insert(0, ACTION_ROOT)

from agent.config import load_config
from agent.loop import ControlAgentLoop
from agent.memory import ensure_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Run JW-FVLA control agent minimal loop.")
    parser.add_argument(
        "--input",
        default=os.path.join(ACTION_ROOT, "demo", "demo_input.jsonl"),
        help="Input JSONL with either prediction field or response field.",
    )
    parser.add_argument(
        "--logs-dir",
        default=os.path.join(ACTION_ROOT, "logs"),
        help="Output logs directory.",
    )
    parser.add_argument(
        "--max-samples",
        type=int,
        default=0,
        help="Process only first N samples, 0 means all.",
    )
    args = parser.parse_args()

    ensure_dir(args.logs_dir)
    os.environ["JW_FVLA_ACTION_LOG_DIR"] = args.logs_dir

    cfg = load_config()
    loop = ControlAgentLoop(cfg)
    episodes = loop.run_file(args.input, max_samples=args.max_samples)

    print(f"processed={len(episodes)}")
    if episodes:
        print("last_episode=" + json.dumps(episodes[-1].to_dict(), ensure_ascii=False))


if __name__ == "__main__":
    main()

