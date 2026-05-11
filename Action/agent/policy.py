from __future__ import annotations

from .schemas import Decision, Prediction
from .skills import flare_mode_skills, routine_mode_skills


class ControlPolicy:
    """Prediction-control decoupling: only consume binary prediction."""

    def decide(self, prediction: Prediction, target_region: str = "N/A") -> Decision:
        if prediction.label == 1:
            return Decision(
                mode="flare_mode",
                reason=f"label=1 (p={prediction.prob:.3f}) -> trigger flare response",
                skills=flare_mode_skills(target_region=target_region),
            )
        return Decision(
            mode="routine_mode",
            reason=f"label=0 (p={prediction.prob:.3f}) -> keep routine observation",
            skills=routine_mode_skills(target_region=target_region),
        )

