from __future__ import annotations

import json
from typing import Any, Dict, List

from .config import AgentConfig
from .executor_sim import SimExecutor
from .memory import append_working_memory
from .policy import ControlPolicy
from .predictor_adapter import PredictorAdapter
from .safety_guard import validate_decision
from .schemas import EpisodeLog, utc_now_iso


class ControlAgentLoop:
    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self.predictor = PredictorAdapter(config)
        self.policy = ControlPolicy()
        self.executor = SimExecutor()

    def run_once(self, sample: Dict[str, Any], index: int) -> EpisodeLog:
        sample_id = str(sample.get("sample_id") or f"sample-{index:04d}")
        prediction = self.predictor.predict(sample)
        target_region = str(
            sample.get("target_region")
            or (sample.get("metadata") or {}).get("region_id")
            or "N/A"
        )
        decision = self.policy.decide(prediction, target_region=target_region)
        safety_passed, _safety_msg = validate_decision(decision, self.config)

        if safety_passed:
            executions = self.executor.execute(decision.skills)
            final_status = "success" if all(e.success for e in executions) else "partial_fail"
        else:
            executions = []
            final_status = "safety_rejected"

        ep = EpisodeLog(
            timestamp=utc_now_iso(),
            sample_id=sample_id,
            prediction=prediction,
            decision=decision,
            safety_passed=safety_passed,
            executions=executions,
            final_status=final_status,
            context={
                "query_present": bool(sample.get("query")),
                "images_count": len(sample.get("images", [])),
                "images_preview": (sample.get("images", []) or [])[:3],
                "target_region": target_region,
                "fusion_reasoning": sample.get("fusion_reasoning", ""),
                # De-ambiguate: these are model predictions, not ground truth labels.
                "pred_label": int(getattr(prediction, "label", 0)),
                "pred_prob": float(getattr(prediction, "prob", 0.0)),
            },
        )
        append_working_memory(self.config.logs_dir, ep)
        return ep

    def run_file(self, input_jsonl: str, max_samples: int = 0) -> List[EpisodeLog]:
        out: List[EpisodeLog] = []
        with open(input_jsonl, "r", encoding="utf-8") as f:
            for idx, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                sample = json.loads(line)
                out.append(self.run_once(sample, idx))
                if max_samples > 0 and len(out) >= max_samples:
                    break
        return out

