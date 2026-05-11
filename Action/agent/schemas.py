from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Prediction:
    label: int
    prob: float
    source: str = "jw-fvla"
    raw: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SkillCall:
    name: str
    params: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Decision:
    mode: str
    reason: str
    skills: List[SkillCall]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "reason": self.reason,
            "skills": [s.to_dict() for s in self.skills],
        }


@dataclass
class SkillExecution:
    skill: SkillCall
    success: bool
    latency_ms: int
    note: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill": self.skill.to_dict(),
            "success": self.success,
            "latency_ms": self.latency_ms,
            "note": self.note,
        }


@dataclass
class EpisodeLog:
    timestamp: str
    sample_id: str
    prediction: Prediction
    decision: Decision
    safety_passed: bool
    executions: List[SkillExecution]
    final_status: str
    context: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "sample_id": self.sample_id,
            "prediction": self.prediction.to_dict(),
            "decision": self.decision.to_dict(),
            "safety_passed": self.safety_passed,
            "executions": [e.to_dict() for e in self.executions],
            "final_status": self.final_status,
            "context": self.context,
        }

