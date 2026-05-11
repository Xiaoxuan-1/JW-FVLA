from __future__ import annotations

from collections import Counter
import json
from typing import Any, Dict, List, Optional, Tuple

import requests


def classify_episode(ep: Dict[str, Any]) -> str:
    ctx = ep.get("context") or {}
    label = int(ctx.get("pred_label") if ctx.get("pred_label") is not None else ep.get("prediction", {}).get("label", 0))
    decision_mode = ep.get("decision", {}).get("mode", "")
    final_status = ep.get("final_status", "")
    ok = final_status == "success"

    if label == 1 and decision_mode == "flare_mode" and ok:
        return "predict_success_capture_success"
    if label == 1 and not ok:
        return "predict_success_but_capture_failed"
    if label == 0 and decision_mode == "flare_mode":
        return "false_alarm_unnecessary_tracking"
    if label == 0 and decision_mode == "routine_mode" and ok:
        return "routine_observe_stable"
    return "other"


def summarize_day(episodes: List[Dict[str, Any]]) -> Dict[str, Any]:
    counts = Counter(classify_episode(ep) for ep in episodes)
    total = len(episodes)
    return {"total": total, "counts": dict(counts)}


def build_experience_prompt(summary: Dict[str, Any], truth_summary: Optional[Dict[str, Any]] = None) -> str:
    c = summary.get("counts", {})
    truth_summary = truth_summary or {}
    conf = truth_summary.get("confusion") or {}
    fp = int(conf.get("fp", 0) or 0)
    fn = int(conf.get("fn", 0) or 0)
    tp = int(conf.get("tp", 0) or 0)
    tn = int(conf.get("tn", 0) or 0)

    lines = [
        "Experience Prompt (auto-generated):",
        "",
        "## Execution outcomes (online)",
        f"- Success captures: {c.get('predict_success_capture_success', 0)}",
        f"- Failed captures: {c.get('predict_success_but_capture_failed', 0)}",
        f"- Control false alarms (pred=0 but flare_mode): {c.get('false_alarm_unnecessary_tracking', 0)}",
        f"- Stable routine observations: {c.get('routine_observe_stable', 0)}",
    ]

    if truth_summary:
        lines.extend(
            [
                "",
                "## Prediction vs truth (post-hoc)",
                f"- Truth source: {truth_summary.get('source', 'N/A')} {truth_summary.get('event_type', '')}".strip(),
                f"- Threshold/window: >= {truth_summary.get('min_class', 'C1.0')} within {truth_summary.get('horizon_hours', 1)}h",
                f"- Confusion (tp/fp/tn/fn): {tp}/{fp}/{tn}/{fn}",
                f"- False alarms (FP): {fp}",
                f"- Missed flares (FN): {fn}",
            ]
        )
        examples = truth_summary.get("examples") or []
        if examples:
            e0 = examples[0]
            lines.append(
                "- Example: sample={sample_id} NOAA={target_region} pred={pred_label} true=1 event={evt_class}@{evt_time}".format(
                    sample_id=e0.get("sample_id", "N/A"),
                    target_region=e0.get("target_region", "N/A"),
                    pred_label=e0.get("pred_label", "N/A"),
                    evt_class=((e0.get("best_event") or {}).get("class") or "N/A"),
                    evt_time=((e0.get("best_event") or {}).get("begin_utc") or "N/A"),
                )
            )

    lines.append("")
    lines.append("- Rule: keep prediction-control decoupled; never generate direct hardware text commands from predictor.")
    if c.get("predict_success_but_capture_failed", 0) > 0:
        lines.append("- Improve fallback: if high-risk mode fails, trigger immediate safe retry plan.")
    if fp > 0:
        lines.append("- Reduce false alarms (FP): require multi-source confirmation (e.g. GOES rise + high prob) before flare_mode.")
    if fn > 0:
        lines.append("- Reduce missed flares (FN): when prob is borderline, consider short high-cadence probe window to hedge.")
    return "\n".join(lines).strip()


def _select_key_cases(episodes: List[Dict[str, Any]], *, max_cases: int = 12) -> List[Dict[str, Any]]:
    """Pick a small set of representative cases for reflection.

    Priority: failures/safety rejects/partial fails, then false alarms, then a few successes.
    """
    def _score(ep: Dict[str, Any]) -> Tuple[int, float]:
        status = str(ep.get("final_status") or "")
        label = int((ep.get("prediction") or {}).get("label", 0))
        prob = float((ep.get("prediction") or {}).get("prob", 0.0) or 0.0)
        mode = str((ep.get("decision") or {}).get("mode", ""))
        # Higher is more important for reflection.
        if status in {"partial_fail", "safety_rejected"}:
            return (300, prob)
        if label == 1 and status != "success":
            return (250, prob)
        if label == 0 and mode == "flare_mode":
            return (200, prob)
        if status == "success":
            return (50, prob)
        return (10, prob)

    ranked = sorted(episodes, key=_score, reverse=True)
    out: List[Dict[str, Any]] = []
    for ep in ranked[: max(1, max_cases)]:
        out.append(
            {
                "timestamp": ep.get("timestamp"),
                "sample_id": ep.get("sample_id"),
                "prediction": ep.get("prediction"),
                "decision": ep.get("decision"),
                "safety_passed": ep.get("safety_passed"),
                "final_status": ep.get("final_status"),
                "executions": ep.get("executions"),
                "context": ep.get("context", {}),
            }
        )
    return out


def llm_reflect_to_experience_prompt(
    *,
    day: str,
    episodes: List[Dict[str, Any]],
    day_summary: Dict[str, Any],
    truth_summary: Optional[Dict[str, Any]] = None,
    dashscope_api_key: str,
    dashscope_url: str,
    dashscope_model: str,
    timeout_s: int = 90,
) -> str:
    """Use LLM to produce concise, actionable experience prompt text.

    Returns empty string if LLM is unavailable or fails.
    """
    if not dashscope_api_key:
        return ""
    key_cases = _select_key_cases(episodes, max_cases=12)
    payload = {
        "model": dashscope_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a safety-critical solar observation control analyst. "
                    "You will be given a day's control episodes (prediction, decision, execution outcomes). "
                    "Return strict JSON only, with fields: "
                    "{lessons: [string], anti_patterns: [string], guardrails: [string]}. "
                    "Each string must be a short, reusable rule suitable to paste into an 'experience prompt' file. "
                    "Avoid vague advice; reference observable signals (GOES rise, prob thresholds, safety rejects). "
                    "Do NOT include any private keys, URLs, or file paths."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "day": day,
                        "summary": day_summary,
                        "truth_summary": truth_summary or {},
                        "episodes_key_cases": key_cases,
                        "style": {
                            "language": "English",
                            "max_items_each": 6,
                            "prefer": "idempotent, testable, conservative",
                        },
                    },
                    ensure_ascii=False,
                ),
            },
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
        lessons = [str(x).strip() for x in (obj.get("lessons") or []) if str(x).strip()]
        anti = [str(x).strip() for x in (obj.get("anti_patterns") or []) if str(x).strip()]
        guards = [str(x).strip() for x in (obj.get("guardrails") or []) if str(x).strip()]
        if not (lessons or anti or guards):
            return ""
        lines: List[str] = [f"# Experience Prompt (LLM reflection) — {day}", ""]
        if lessons:
            lines.append("## Lessons")
            lines.extend([f"- {x}" for x in lessons[:6]])
            lines.append("")
        if anti:
            lines.append("## Anti-patterns to avoid")
            lines.extend([f"- {x}" for x in anti[:6]])
            lines.append("")
        if guards:
            lines.append("## Guardrails")
            lines.extend([f"- {x}" for x in guards[:6]])
            lines.append("")
        return "\n".join(lines).strip()
    except Exception:
        return ""

