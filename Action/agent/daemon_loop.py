from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .config import AgentConfig
from .control_router import build_control_plan
from .data_pipeline import RegionSample, build_hourly_region_samples
from .fusion_judge import (
    judge_with_qwen,
    load_long_term_experience_snippets,
    load_recent_memory,
    load_skills_experience,
)
from .fvla_infer import infer_regions_batch
from .goes_monitor import GoesMonitor
from .loop import ControlAgentLoop
from .memory import ensure_dir, replay_day_to_long_term

logger = logging.getLogger(__name__)


class FvlaDaemon:
    def __init__(self, config: AgentConfig, action_root: str) -> None:
        self.action_root = action_root
        resolved_logs_dir = _resolve_runtime_data_dir(action_root, config.logs_dir)
        self.config = replace(config, logs_dir=resolved_logs_dir)
        self.goes = GoesMonitor(
            near_c_threshold=self.config.goes_near_c_threshold,
            rise_ratio=self.config.goes_rise_ratio,
            required_rises=self.config.goes_required_rises,
        )
        self.last_hourly_slot: Optional[str] = None
        self.last_goes_minute: Optional[str] = None
        self.last_goes_poll_ts: Optional[datetime] = None
        self.last_alert_ts: Optional[datetime] = None
        self._last_seen_utc_date: Optional[str] = None
        self.hourly_region_scores: List[Dict[str, Any]] = []
        self.hourly_sample_map: Dict[str, RegionSample] = {}
        cfg_for_control = replace(self.config, predictor_mode="input_prediction")
        self.control_loop = ControlAgentLoop(cfg_for_control)
        ensure_dir(self.config.logs_dir)

    def run_hourly_batch(self, now_utc: datetime) -> None:
        try:
            report_date = now_utc.strftime("%Y-%m-%d")
            runtime_data_dir = _resolve_runtime_data_dir(self.action_root, self.config.runtime_data_dir)
            samples, summary = build_hourly_region_samples(
                runtime_data_dir=runtime_data_dir,
                report_date=report_date,
                max_regions=self.config.max_regions_per_hour,
                n_frames=self.config.hmi_frames_per_region,
                lookback_image_count=self.config.hmi_lookback_image_count,
                max_scan_days=self.config.hmi_max_scan_days,
                crop_size=self.config.hmi_crop_size,
            )
            records = []
            self.hourly_sample_map = {}
            for s in samples:
                rec = s.to_record()
                rec["region_id"] = s.region_id
                records.append(rec)
                self.hourly_sample_map[s.region_id] = s

            infer_results = infer_regions_batch(
                api_base=self.config.jwfvla_api_base,
                model=self.config.jwfvla_model,
                samples=records,
                timeout_s=self.config.jwfvla_timeout_seconds,
            )
            scores: List[Dict[str, Any]] = []
            infer_errors: List[Dict[str, str]] = []
            for r in infer_results:
                if r.error:
                    infer_errors.append(
                        {
                            "sample_id": r.sample_id,
                            "region_id": r.region_id,
                            "error": r.error,
                        }
                    )
                    logger.warning("infer failed sample=%s region=%s err=%s", r.sample_id, r.region_id, r.error)
                    continue
                scores.append(
                    {
                        "sample_id": r.sample_id,
                        "region_id": r.region_id,
                        "label": r.label,
                        "prob": r.prob,
                        "raw_text": r.raw_text[:300],
                    }
                )
            scores.sort(key=lambda x: float(x.get("prob", 0.0)), reverse=True)
            self.hourly_region_scores = scores
            base_dir = str(summary.get("base_dir") or runtime_data_dir)
            infer_dump = {
                "report_date": report_date,
                "run_hour_utc": now_utc.strftime("%H"),
                "api_base": self.config.jwfvla_api_base,
                "model": self.config.jwfvla_model,
                "input_samples": len(records),
                "scored_samples": len(scores),
                "error_samples": len(infer_errors),
                "scores": scores,
                "errors": infer_errors,
            }
            infer_dump_path = os.path.join(base_dir, "sources", "infer_summary.json")
            _write_json(infer_dump_path, infer_dump)
            self._run_hourly_control(now_utc)

            logger.info(
                "hourly batch done report_date=%s filtered=%s samples=%s scored=%s data_errors=%s infer_errors=%s",
                report_date,
                summary.get("regions_filtered"),
                summary.get("samples_ready"),
                len(scores),
                len(summary.get("errors", [])),
                len(infer_errors),
            )
            logger.debug("hourly summary: %s", json.dumps(summary, ensure_ascii=False))
        except Exception as ex:
            logger.exception("hourly batch failed: %s", ex)

    def _run_hourly_control(self, now_utc: datetime) -> None:
        if not self.hourly_region_scores:
            logger.warning("hourly control skipped: no region scores available")
            return
        top = self.hourly_region_scores[0]
        target_region = str(top.get("region_id") or "N/A")
        label = 1 if int(top.get("label", 0)) == 1 else 0
        prob = float(top.get("prob", 0.5))
        sample = {
            "sample_id": f"hourly-control-{now_utc.strftime('%Y%m%d-%H%M%S')}",
            "prediction": {"label": label, "prob": prob},
            "target_region": target_region,
            "fusion_reasoning": "hourly batch default routing",
            "query": "hourly batch control routing",
            "images": self.hourly_sample_map.get(target_region).images[:3]
            if target_region in self.hourly_sample_map
            else [],
            "metadata": {
                "source": "hourly_batch",
                "region_score": top,
            },
        }
        ep = self.control_loop.run_once(sample, index=1)
        logger.info(
            "hourly control executed mode=%s target_region=%s status=%s prob=%.3f",
            ep.decision.mode,
            target_region,
            ep.final_status,
            prob,
        )

    def maybe_trigger_goes_decision(self, now_utc: datetime) -> None:
        if self.last_goes_poll_ts is not None:
            elapsed = (now_utc - self.last_goes_poll_ts).total_seconds()
            if elapsed < self.config.daemon_goes_interval_seconds:
                return
        self.last_goes_poll_ts = now_utc

        minute_slot = now_utc.strftime("%Y-%m-%d-%H-%M")
        if minute_slot == self.last_goes_minute:
            return
        self.last_goes_minute = minute_slot

        runtime_data_dir = _resolve_runtime_data_dir(self.action_root, self.config.runtime_data_dir)
        goes_dump = os.path.join(
            runtime_data_dir,
            now_utc.strftime("%Y-%m-%d"),
            now_utc.strftime("%H"),
            "sources",
            "goes_primary_xrays_7day_live.json",
        )
        point = self.goes.sample_once(dump_path=goes_dump)
        if point is None:
            return
        triggered, goes_context = self.goes.check_trigger()
        if not triggered:
            return
        if self.last_alert_ts:
            delta_min = (now_utc - self.last_alert_ts).total_seconds() / 60.0
            if delta_min < self.config.goes_cooldown_minutes:
                logger.info("goes trigger ignored due to cooldown %.1fmin", delta_min)
                return

        if not self.hourly_region_scores:
            logger.warning("goes trigger fired but no hourly region scores yet")
            return

        memory_items = load_recent_memory(self.config.logs_dir, days=3)
        skills_text = load_skills_experience(os.path.join(self.action_root, "agent"))
        long_term_experience = load_long_term_experience_snippets(self.config.logs_dir, limit=6)
        fusion = judge_with_qwen(
            dashscope_api_key=self.config.dashscope_api_key,
            dashscope_url=self.config.dashscope_base_url,
            dashscope_model=self.config.dashscope_model,
            goes_context=goes_context,
            region_scores=self.hourly_region_scores,
            memory_items=memory_items,
            skills_experience_text=skills_text,
            long_term_experience=long_term_experience,
            timeout_s=60,
        )
        plan = build_control_plan(fusion.to_dict())
        mode = str(plan.get("mode") or "routine_mode")
        target_region = str(plan.get("target_region") or "N/A")
        chosen = next((s for s in self.hourly_region_scores if str(s.get("region_id")) == target_region), None)
        prob = float(chosen.get("prob", 0.5)) if chosen else 0.5
        label = 1 if mode == "flare_mode" else 0
        sample = {
            "sample_id": f"goes-fusion-{now_utc.strftime('%Y%m%d-%H%M%S')}",
            "prediction": {"label": label, "prob": prob},
            "target_region": target_region,
            "fusion_reasoning": fusion.reasoning_summary,
            "query": "fusion judgement control routing",
            "images": self.hourly_sample_map.get(target_region).images[:3]
            if target_region in self.hourly_sample_map
            else [],
            "metadata": {
                "goes_context": goes_context,
                "fusion_result": fusion.to_dict(),
                "control_plan": plan,
            },
        }
        ep = self.control_loop.run_once(sample, index=1)
        self.last_alert_ts = now_utc
        logger.info(
            "fusion control executed mode=%s target_region=%s status=%s source=%s",
            mode,
            target_region,
            ep.final_status,
            fusion.source,
        )

    def step(self, now_utc: Optional[datetime] = None) -> None:
        now = now_utc or datetime.now(timezone.utc)
        today = now.strftime("%Y-%m-%d")
        if self._last_seen_utc_date is None:
            y = (now.date() - timedelta(days=1)).isoformat()
            try:
                rec = replay_day_to_long_term(
                    self.config.logs_dir,
                    y,
                    skip_if_exists=True,
                    dashscope_api_key=self.config.dashscope_api_key,
                    dashscope_url=self.config.dashscope_base_url,
                    dashscope_model=self.config.dashscope_model,
                    skills_base_dir=os.path.join(self.action_root, "agent"),
                    truth_min_class=self.config.truth_min_class,
                    truth_horizon_hours=self.config.truth_horizon_hours,
                )
                if rec:
                    logger.info("daily replay startup catch-up written for UTC day=%s", y)
            except Exception as ex:
                logger.exception("daily replay startup catch-up failed day=%s: %s", y, ex)
            self._last_seen_utc_date = today
        elif today != self._last_seen_utc_date:
            completed = self._last_seen_utc_date
            try:
                rec = replay_day_to_long_term(
                    self.config.logs_dir,
                    completed,
                    skip_if_exists=True,
                    dashscope_api_key=self.config.dashscope_api_key,
                    dashscope_url=self.config.dashscope_base_url,
                    dashscope_model=self.config.dashscope_model,
                    skills_base_dir=os.path.join(self.action_root, "agent"),
                    truth_min_class=self.config.truth_min_class,
                    truth_horizon_hours=self.config.truth_horizon_hours,
                )
                if rec:
                    logger.info("daily replay written for completed UTC day=%s", completed)
                else:
                    logger.info(
                        "daily replay skipped for UTC day=%s (already in long-term or duplicate guard)",
                        completed,
                    )
            except Exception as ex:
                logger.exception("daily replay failed for UTC day=%s: %s", completed, ex)
            self._last_seen_utc_date = today

        slot = now.strftime("%Y-%m-%d-%H")
        if now.minute == 0 and slot != self.last_hourly_slot:
            self.run_hourly_batch(now)
            self.last_hourly_slot = slot
        try:
            self.maybe_trigger_goes_decision(now)
        except Exception as ex:
            logger.exception("goes decision step failed: %s", ex)

    def run_forever(self, *, max_steps: int = 0) -> None:
        logger.info("daemon started tick_seconds=%s", self.config.daemon_tick_seconds)
        steps = 0
        while True:
            self.step()
            steps += 1
            if max_steps > 0 and steps >= max_steps:
                logger.info("daemon stopped by max_steps=%s", max_steps)
                return
            time.sleep(max(1, self.config.daemon_tick_seconds))


def _resolve_runtime_data_dir(action_root: str, configured: str) -> str:
    if os.path.isabs(configured):
        return configured
    return os.path.normpath(os.path.join(action_root, configured))


def _write_json(path: str, obj: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
