from __future__ import annotations

from typing import Any, Dict, List

from .schemas import SkillCall
from .skills import flare_mode_skills, routine_mode_skills


def build_control_plan(fusion_result: Dict[str, Any]) -> Dict[str, Any]:
    mode = str(fusion_result.get("recommended_mode") or "routine_mode")
    target_region = str(fusion_result.get("target_region") or "N/A")
    model_plan = fusion_result.get("command_plan") or []
    if isinstance(model_plan, list) and model_plan:
        return {"mode": mode, "target_region": target_region, "skills": model_plan}

    base_skills: List[SkillCall]
    if mode == "flare_mode":
        base_skills = flare_mode_skills(target_region=target_region)
    else:
        base_skills = routine_mode_skills(target_region=target_region)
    return {
        "mode": mode,
        "target_region": target_region,
        "skills": [{"name": s.name, "params": s.params} for s in base_skills],
    }
