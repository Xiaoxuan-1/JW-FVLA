from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone


CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ACTION_ROOT = os.path.dirname(CURRENT_DIR)
if ACTION_ROOT not in sys.path:
    sys.path.insert(0, ACTION_ROOT)

from agent.config import load_config
from agent.memory import read_jsonl, replay_day_to_long_term, working_memory_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay one-day episodes and build summary.")
    parser.add_argument("--logs-dir", default=os.path.join(ACTION_ROOT, "logs"))
    parser.add_argument("--day", default=None, help="UTC day in YYYY-MM-DD; default today.")
    parser.add_argument(
        "--report",
        default=os.path.join(ACTION_ROOT, "demo", "demo_report.md"),
        help="Markdown report output path.",
    )
    args = parser.parse_args()

    day = args.day or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    wm = working_memory_path(args.logs_dir, day=day)
    episodes = read_jsonl(wm)
    cfg = load_config()
    long_term_record = replay_day_to_long_term(
        args.logs_dir,
        day,
        skip_if_exists=False,
        dashscope_api_key=cfg.dashscope_api_key,
        dashscope_url=cfg.dashscope_base_url,
        dashscope_model=cfg.dashscope_model,
        skills_base_dir=os.path.join(ACTION_ROOT, "agent"),
        truth_min_class=cfg.truth_min_class,
        truth_horizon_hours=cfg.truth_horizon_hours,
    )
    summary = long_term_record["summary"]
    prompt = long_term_record.get("chosen_experience_prompt") or long_term_record["experience_prompt"]
    truth = long_term_record.get("truth", {})

    os.makedirs(os.path.dirname(args.report), exist_ok=True)
    with open(args.report, "w", encoding="utf-8") as f:
        f.write("# JW-FVLA Control Agent Demo Report\n\n")
        f.write(f"- Day: `{day}`\n")
        f.write(f"- Working memory file: `{wm}`\n")
        f.write(f"- Total episodes: `{summary.get('total', 0)}`\n\n")
        f.write("## Review Statistics\n\n")
        for k, v in sorted(summary.get("counts", {}).items()):
            f.write(f"- {k}: {v}\n")
        if truth:
            f.write("\n## Truth (post-hoc, from SWPC edited_events)\n\n")
            f.write(f"- enabled: `{truth.get('enabled')}`\n")
            f.write(f"- min_class: `{truth.get('min_class')}`\n")
            f.write(f"- horizon_hours: `{truth.get('horizon_hours')}`\n")
            f.write(f"- evaluated: `{truth.get('evaluated')}`\n")
            f.write(f"- confusion: `{truth.get('confusion')}`\n")
        f.write("\n## Experience Prompt\n\n")
        f.write("```text\n")
        f.write(prompt + "\n")
        f.write("```\n\n")
        f.write("## Closed-loop Diagram\n\n")
        f.write("```mermaid\n")
        f.write("flowchart TD\n")
        f.write("    prediction[Prediction_0_or_1] --> policy[RulePolicy]\n")
        f.write("    policy --> skills[SkillSequence]\n")
        f.write("    skills --> safety[SafetyGuard]\n")
        f.write("    safety --> executor[SimExecutor]\n")
        f.write("    executor --> wm[WorkingMemory]\n")
        f.write("    wm --> review[DailyReview]\n")
        f.write("    review --> ltm[LongTermMemory]\n")
        f.write("    ltm --> nextLoop[NextObservation]\n")
        f.write("```\n")

        if episodes:
            ep0 = episodes[0]
            pred = ep0.get("prediction", {})
            ctx = ep0.get("context", {})
            raw = pred.get("raw", {})
            f.write("\n## Evidence: 30-image model input\n\n")
            f.write(f"- sample_id: `{ep0.get('sample_id', 'unknown')}`\n")
            f.write(f"- images_count: `{ctx.get('images_count', 'unknown')}`\n")
            f.write(f"- images_preview: `{ctx.get('images_preview', [])}`\n")
            f.write(f"- pred_label: `{ctx.get('pred_label', pred.get('label', 'unknown'))}`\n")
            f.write(f"- pred_prob: `{ctx.get('pred_prob', pred.get('prob', 'unknown'))}`\n")
            f.write(f"- wrapper_input_images_count: `{raw.get('input_images_count', 'unknown')}`\n")
            f.write("\nRaw model text excerpt:\n\n")
            f.write("```text\n")
            raw_text = str(raw.get("raw_text", ""))
            f.write((raw_text[:800] + ("..." if len(raw_text) > 800 else "")) + "\n")
            f.write("```\n")

    print(json.dumps(long_term_record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

