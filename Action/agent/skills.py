from __future__ import annotations

from typing import List

from .schemas import SkillCall


def flare_mode_skills(target_region: str = "N/A") -> List[SkillCall]:
    return [
        SkillCall("set_exposure", {"exposure_ms": 20}),
        SkillCall("set_frame_rate", {"fps": 40}),
        SkillCall("start_tracking", {"mode": "aggressive", "target_region": target_region}),
    ]


def routine_mode_skills(target_region: str = "N/A") -> List[SkillCall]:
    return [
        SkillCall("set_exposure", {"exposure_ms": 60}),
        SkillCall("set_frame_rate", {"fps": 10}),
        SkillCall("start_tracking", {"mode": "conservative", "target_region": target_region}),
        SkillCall("safe_idle", {"seconds": 3}),
    ]

