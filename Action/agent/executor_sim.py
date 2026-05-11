from __future__ import annotations

import random
from typing import List

from .schemas import SkillCall, SkillExecution


class SimExecutor:
    """Simulation-only hardware executor for safe dry-runs."""

    def __init__(self, seed: int = 7) -> None:
        self._rng = random.Random(seed)

    def execute(self, calls: List[SkillCall]) -> List[SkillExecution]:
        results: List[SkillExecution] = []
        for c in calls:
            latency = self._rng.randint(30, 200)
            success = True
            note = "ok"
            # Keep deterministic success for minimal closed-loop demo.
            results.append(
                SkillExecution(
                    skill=c,
                    success=success,
                    latency_ms=latency,
                    note=note,
                )
            )
        return results

