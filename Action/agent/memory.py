from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .flare_truth import extract_xra_events, load_edited_events, occurred_within
from .reflection import build_experience_prompt, llm_reflect_to_experience_prompt, summarize_day
from .schemas import EpisodeLog


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def working_memory_path(logs_dir: str, day: str | None = None) -> str:
    d = day or today_utc()
    return os.path.join(logs_dir, "working_memory", f"{d}.jsonl")


def long_term_memory_path(logs_dir: str) -> str:
    return os.path.join(logs_dir, "long_term_memory.jsonl")


def append_working_memory(logs_dir: str, episode: EpisodeLog) -> str:
    path = working_memory_path(logs_dir)
    ensure_dir(os.path.dirname(path))
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(episode.to_dict(), ensure_ascii=False) + "\n")
    return path


def read_jsonl(path: str) -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        return []
    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def append_long_term_memory(logs_dir: str, summary: Dict[str, Any]) -> str:
    path = long_term_memory_path(logs_dir)
    ensure_dir(os.path.dirname(path))
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(summary, ensure_ascii=False) + "\n")
    return path


def long_term_memory_has_day(logs_dir: str, day: str) -> bool:
    for row in read_jsonl(long_term_memory_path(logs_dir)):
        if row.get("day") == day:
            return True
    return False


def _get_long_term_record_for_day(logs_dir: str, day: str) -> Optional[Dict[str, Any]]:
    for row in read_jsonl(long_term_memory_path(logs_dir)):
        if row.get("day") == day:
            return row
    return None


def replay_day_to_long_term(
    logs_dir: str,
    day: str,
    *,
    skip_if_exists: bool = True,
    dashscope_api_key: str = "",
    dashscope_url: str = "",
    dashscope_model: str = "",
    skills_base_dir: str = "",
    truth_min_class: str = "C1.0",
    truth_horizon_hours: int = 1,
) -> Optional[Dict[str, Any]]:
    """Summarize one UTC calendar day from working memory and append to long-term memory.

    When ``skip_if_exists`` is True, does nothing if ``day`` is already recorded in
    ``long_term_memory.jsonl`` (idempotent for daemon + restarts).
    """
    wm = working_memory_path(logs_dir, day=day)
    episodes = read_jsonl(wm)
    summary = summarize_day(episodes)

    # Ground-truth backfill (post-hoc): match SWPC edited XRA events by NOAA region.
    # This provides an online evaluation label for each episode: whether >=C1 flare happens
    # within the next N hours for the episode's target_region.
    truth = {
        "enabled": True,
        "source": "swpc_edited_events",
        "event_type": "XRA",
        "min_class": str(truth_min_class),
        "horizon_hours": int(truth_horizon_hours),
        "evaluated": 0,
        "positive": 0,
        "negative": 0,
        "unknown": 0,
        "confusion": {"tp": 0, "fp": 0, "tn": 0, "fn": 0},
        "examples": [],
    }
    try:
        rows = load_edited_events(timeout_s=30)
        xra_events = extract_xra_events(rows)
        horizon = timedelta(hours=int(truth["horizon_hours"]))
        for ep in episodes:
            ts_raw = ep.get("timestamp")
            target = (ep.get("context") or {}).get("target_region")
            try:
                region = int(str(target))
            except (TypeError, ValueError):
                truth["unknown"] += 1
                continue
            try:
                t = datetime.fromisoformat(str(ts_raw))
            except Exception:
                truth["unknown"] += 1
                continue
            if t.tzinfo is None:
                t = t.replace(tzinfo=timezone.utc)
            else:
                t = t.astimezone(timezone.utc)
            gt, best = occurred_within(
                events=xra_events,
                region=region,
                start_utc=t,
                horizon=horizon,
                min_class=str(truth["min_class"]),
            )
            truth["evaluated"] += 1
            if gt:
                truth["positive"] += 1
            else:
                truth["negative"] += 1

            pred = int(
                (ep.get("context") or {}).get("pred_label")
                if (ep.get("context") or {}).get("pred_label") is not None
                else (ep.get("prediction") or {}).get("label", 0)
                or 0
            )
            if pred == 1 and gt:
                truth["confusion"]["tp"] += 1
            elif pred == 1 and not gt:
                truth["confusion"]["fp"] += 1
            elif pred == 0 and gt:
                truth["confusion"]["fn"] += 1
            else:
                truth["confusion"]["tn"] += 1

            if best is not None and len(truth["examples"]) < 8:
                truth["examples"].append(
                    {
                        "sample_id": ep.get("sample_id"),
                        "target_region": region,
                        "episode_time_utc": t.isoformat(),
                        "pred_label": pred,
                        "gt_within_horizon": True,
                        "best_event": {"begin_utc": best.begin_utc.isoformat(), "class": best.class_text},
                    }
                )
    except Exception:
        # If SWPC is unreachable, keep truth as unknown-only.
        truth["enabled"] = False

    rule_prompt = build_experience_prompt(summary, truth_summary=truth)
    llm_prompt = llm_reflect_to_experience_prompt(
        day=day,
        episodes=episodes,
        day_summary=summary,
        truth_summary=truth,
        dashscope_api_key=dashscope_api_key,
        dashscope_url=dashscope_url,
        dashscope_model=dashscope_model,
    )
    chosen_prompt = llm_prompt or rule_prompt
    skills_update = ""
    if skills_base_dir and chosen_prompt:
        try:
            skills_update = _append_skills_experience(skills_base_dir, day=day, text=chosen_prompt)
        except Exception:
            skills_update = ""
    long_term_record: Dict[str, Any] = {
        "day": day,
        "summary": summary,
        "truth": truth,
        "experience_prompt": rule_prompt,
        "llm_experience_prompt": llm_prompt,
        "chosen_experience_prompt": chosen_prompt,
        "skills_experience_updated": bool(skills_update),
        "skills_experience_path": skills_update,
        "source_working_memory": wm,
    }
    if skip_if_exists and long_term_memory_has_day(logs_dir, day):
        # Do not append duplicate day record; still update skills_experience.md to reflect new evaluation/reflection.
        return long_term_record

    append_long_term_memory(logs_dir, long_term_record)
    return long_term_record


def _append_skills_experience(base_dir: str, *, day: str, text: str) -> str:
    """Append a day-stamped experience section to skills_experience.md.

    Idempotent by day header: if '## <day>' exists, replace that section in-place.
    Returns file path if updated, otherwise empty string.
    """
    path = os.path.join(base_dir, "skills_experience.md")
    os.makedirs(base_dir, exist_ok=True)
    existing = ""
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            existing = f.read()
    day_header = f"## {day}"

    block_lines: List[str] = []
    block_lines.append(day_header)
    block_lines.append("")
    block_lines.append(text.strip())
    block_lines.append("")

    new_block = "\n".join(block_lines)

    if day_header in existing:
        # Replace section from day header up to next "## " header (or EOF).
        import re

        pattern = re.compile(rf"(^##\s+{re.escape(day)}\s*$)([\s\S]*?)(?=^##\s+|\Z)", re.MULTILINE)
        replaced, n = pattern.subn(lambda m: new_block.rstrip() + "\n", existing)
        if n <= 0:
            return ""
        with open(path, "w", encoding="utf-8") as f:
            f.write(replaced.rstrip() + "\n")
        return path

    with open(path, "a", encoding="utf-8") as f:
        if existing and not existing.endswith("\n"):
            f.write("\n")
        f.write(new_block)
    return path

