from __future__ import annotations

from typing import Tuple

from .config import AgentConfig
from .schemas import Decision


def validate_decision(decision: Decision, config: AgentConfig) -> Tuple[bool, str]:
    seen = set()
    for call in decision.skills:
        if call.name in seen:
            return False, f"duplicate skill call: {call.name}"
        seen.add(call.name)

        if call.name == "set_exposure":
            v = int(call.params.get("exposure_ms", -1))
            if v < config.min_exposure_ms or v > config.max_exposure_ms:
                return False, f"exposure out of bounds: {v}"
        elif call.name == "set_frame_rate":
            v = int(call.params.get("fps", -1))
            if v < config.min_fps or v > config.max_fps:
                return False, f"fps out of bounds: {v}"
        elif call.name == "start_tracking":
            if call.params.get("mode") not in {"aggressive", "conservative"}:
                return False, "invalid tracking mode"
        elif call.name == "safe_idle":
            v = int(call.params.get("seconds", 0))
            if v < 0 or v > 60:
                return False, f"idle seconds out of bounds: {v}"
        else:
            return False, f"unknown skill: {call.name}"

    return True, "ok"

