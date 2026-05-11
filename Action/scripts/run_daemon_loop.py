from __future__ import annotations

import argparse
import logging
import os
import sys

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ACTION_ROOT = os.path.dirname(CURRENT_DIR)
if ACTION_ROOT not in sys.path:
    sys.path.insert(0, ACTION_ROOT)

from agent.config import load_config
from agent.daemon_loop import FvlaDaemon
from agent.memory import ensure_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Run JW-FVLA always-on daemon loop.")
    parser.add_argument("--max-steps", type=int, default=0, help="Debug only. 0 means run forever.")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )

    cfg = load_config()
    ensure_dir(cfg.logs_dir)
    daemon = FvlaDaemon(config=cfg, action_root=ACTION_ROOT)
    daemon.run_forever(max_steps=args.max_steps)


if __name__ == "__main__":
    main()
