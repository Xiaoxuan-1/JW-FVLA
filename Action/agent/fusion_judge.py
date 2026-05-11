from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import requests

from .memory import long_term_memory_path, read_jsonl, working_memory_path


@dataclass
class FusionDecision:
    target_region: str
    risk_level: str
    recommended_mode: str
    reasoning_summary: str
    command_plan: List[Dict[str, Any]]
    source: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_region": self.target_region,
            "risk_level": self.risk_level,
            "recommended_mode": self.recommended_mode,
            "reasoning_summary": self.reasoning_summary,
            "command_plan": self.command_plan,
            "source": self.source,
        }


def load_skills_experience(base_dir: str) -> str:
    path = os.path.join(base_dir, "skills_experience.md")
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()


def load_long_term_experience_snippets(logs_dir: str, *, limit: int = 6, max_chars: int = 2000) -> List[str]:
    """Recent experience prompts for retrieval-augmented fusion."""
    out: List[str] = []
    rows = read_jsonl(long_term_memory_path(logs_dir))
    for row in reversed(rows[-50:]):
        txt = (
            str(row.get("chosen_experience_prompt") or "").strip()
            or str(row.get("llm_experience_prompt") or "").strip()
            or str(row.get("experience_prompt") or "").strip()
        )
        if not txt:
            continue
        out.append(txt[:max_chars])
        if len(out) >= max(1, limit):
            break
    return out


def load_recent_memory(logs_dir: str, days: int = 3) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc).date()
    for i in range(days):
        day = (now - timedelta(days=i)).strftime("%Y-%m-%d")
        out.extend(read_jsonl(working_memory_path(logs_dir, day=day))[-30:])
    out.extend(read_jsonl(long_term_memory_path(logs_dir))[-10:])
    return out[-60:]


def _default_from_scores(region_scores: List[Dict[str, Any]], reason: str) -> FusionDecision:
    if region_scores:
        top = max(region_scores, key=lambda r: float(r.get("prob", 0.0)))
        target = str(top.get("region_id", "N/A"))
        prob = float(top.get("prob", 0.0))
    else:
        target = "N/A"
        prob = 0.0
    mode = "flare_mode" if prob >= 0.5 else "routine_mode"
    risk = "high" if prob >= 0.7 else ("medium" if prob >= 0.5 else "low")
    cmd = [
        {"name": "set_exposure", "params": {"exposure_ms": 20 if mode == "flare_mode" else 60}},
        {"name": "set_frame_rate", "params": {"fps": 40 if mode == "flare_mode" else 10}},
        {"name": "start_tracking", "params": {"mode": "aggressive" if mode == "flare_mode" else "conservative", "target_region": target}},
    ]
    return FusionDecision(
        target_region=target,
        risk_level=risk,
        recommended_mode=mode,
        reasoning_summary=reason,
        command_plan=cmd,
        source="fallback",
    )


def judge_with_qwen(
    *,
    dashscope_api_key: str,
    dashscope_url: str,
    dashscope_model: str,
    goes_context: Dict[str, Any],
    region_scores: List[Dict[str, Any]],
    memory_items: List[Dict[str, Any]],
    skills_experience_text: str,
    long_term_experience: Optional[List[str]] = None,
    timeout_s: int = 60,
) -> FusionDecision:
    if not dashscope_api_key:
        return _default_from_scores(region_scores, "missing DASHSCOPE_API_KEY, fallback to highest JW-FVLA score")

    prompt = {
        "task": "Decide which active region is most likely to flare soon and output control recommendation.",
        "goes_context": goes_context,
        "region_scores": region_scores,
        "recent_memory": memory_items[-15:],
        "skills_experience": skills_experience_text[:3000],
        "long_term_experience_snippets": (long_term_experience or [])[:6],
        "output_schema": {
            "target_region": "string",
            "risk_level": "low|medium|high",
            "recommended_mode": "flare_mode|routine_mode",
            "reasoning_summary": "string",
            "command_plan": [{"name": "string", "params": {"k": "v"}}],
        },
    }
    payload = {
        "model": dashscope_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a solar operation decision assistant. "
                    "Return strict JSON only. Use provided schema fields only."
                ),
            },
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
        ],
        "temperature": 0.1,
    }
    headers = {
        "Authorization": f"Bearer {dashscope_api_key}",
        "Content-Type": "application/json",
    }
    try:
        r = requests.post(dashscope_url, headers=headers, json=payload, timeout=timeout_s)
        r.raise_for_status()
        j = r.json()
        content = str(j["choices"][0]["message"]["content"]).strip()
        obj = json.loads(content)
        return FusionDecision(
            target_region=str(obj.get("target_region", "N/A")),
            risk_level=str(obj.get("risk_level", "medium")),
            recommended_mode=str(obj.get("recommended_mode", "routine_mode")),
            reasoning_summary=str(obj.get("reasoning_summary", "")),
            command_plan=list(obj.get("command_plan", [])),
            source="dashscope-qwen",
        )
    except Exception as ex:
        return _default_from_scores(region_scores, f"dashscope call failed: {ex}")
