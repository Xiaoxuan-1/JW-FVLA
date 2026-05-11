from __future__ import annotations

import json
import os
import subprocess
from typing import Any, Dict

from .config import AgentConfig
from .schemas import Prediction


class PredictorAdapter:
    """
    Adapter for prediction output.

    Current minimal implementation supports:
    - input_prediction: consume record["prediction"] = {"label":0|1, "prob":float}
    - response_field: consume record["response"] as proxy prediction in offline replay
    - external_cmd: call a custom command that returns one-line JSON {"label":0|1,"prob":0.xx}
    """

    def __init__(self, config: AgentConfig) -> None:
        self.config = config

    def predict(self, record: Dict[str, Any]) -> Prediction:
        mode = self.config.predictor_mode
        if mode == "input_prediction":
            pred = record.get("prediction") or {}
            label = int(pred.get("label", 0))
            prob = float(pred.get("prob", self.config.default_prob))
            return Prediction(label=1 if label == 1 else 0, prob=max(0.0, min(prob, 1.0)), raw=pred)

        if mode == "response_field":
            response = str(record.get("response", "0")).strip()
            label = 1 if response == "1" else 0
            return Prediction(
                label=label,
                prob=self.config.default_prob,
                source="jw-fvla-response-proxy",
                raw={"response": response},
            )

        if mode == "external_cmd":
            cmd = os.getenv("JW_FVLA_PREDICT_CMD", "").strip()
            if not cmd:
                raise ValueError("JW_FVLA_PREDICT_CMD is required for external_cmd mode")
            payload = json.dumps(record, ensure_ascii=False)
            env = dict(os.environ)
            env["JW_FVLA_SAMPLE_JSON"] = payload
            proc = subprocess.run(
                ["/bin/bash", "-lc", cmd],
                input=payload,
                text=True,
                capture_output=True,
                check=False,
                env=env,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"predict command failed: {proc.stderr.strip()[:300]}")
            line = (proc.stdout or "").strip().splitlines()
            if not line:
                raise RuntimeError("predict command returned empty stdout")
            obj = json.loads(line[-1])
            label = 1 if int(obj.get("label", 0)) == 1 else 0
            prob = float(obj.get("prob", self.config.default_prob))
            return Prediction(
                label=label,
                prob=max(0.0, min(prob, 1.0)),
                source="jw-fvla-external-cmd",
                raw=obj,
            )

        raise ValueError(f"unsupported predictor mode: {mode}")

