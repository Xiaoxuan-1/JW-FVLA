from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from typing import Deque, Dict, List, Optional, Tuple

import requests

GOES_XRAY_URL = "https://services.swpc.noaa.gov/json/goes/primary/xrays-7-day.json"
GOES_TARGET_ENERGY = "0.1-0.8nm"


@dataclass
class GoesPoint:
    ts: datetime
    flux: float

    def to_dict(self) -> Dict[str, str]:
        return {"time_utc": self.ts.isoformat(), "flux": f"{self.flux:.3e}"}


class GoesMonitor:
    def __init__(
        self,
        *,
        near_c_threshold: float,
        rise_ratio: float,
        required_rises: int,
        max_points: int = 8,
    ) -> None:
        self.near_c_threshold = near_c_threshold
        self.rise_ratio = rise_ratio
        self.required_rises = required_rises
        self.points: Deque[GoesPoint] = deque(maxlen=max_points)

    def fetch_latest(self, timeout: int = 30, dump_path: Optional[str] = None) -> Optional[GoesPoint]:
        r = requests.get(GOES_XRAY_URL, timeout=timeout)
        r.raise_for_status()
        rows = r.json()
        filtered: List[Tuple[datetime, float]] = []
        filtered_rows: List[Dict[str, object]] = []
        for row in rows:
            if str(row.get("energy", "")).strip() != GOES_TARGET_ENERGY:
                continue
            ts = _parse_time(row.get("time_tag"))
            if ts is None:
                continue
            try:
                flux = float(row.get("flux"))
            except (TypeError, ValueError):
                continue
            filtered.append((ts, flux))
            filtered_rows.append(row)
        if dump_path:
            os.makedirs(os.path.dirname(dump_path), exist_ok=True)
            with open(dump_path, "w", encoding="utf-8") as f:
                json.dump(filtered_rows, f, ensure_ascii=False, indent=2)
        if not filtered:
            return None
        filtered.sort(key=lambda x: x[0])
        ts, flux = filtered[-1]
        return GoesPoint(ts=ts, flux=flux)

    def sample_once(self, dump_path: Optional[str] = None) -> Optional[GoesPoint]:
        try:
            point = self.fetch_latest(dump_path=dump_path)
        except Exception:
            return None
        if point is None:
            return None
        if self.points and self.points[-1].ts == point.ts:
            return self.points[-1]
        self.points.append(point)
        return point

    def check_trigger(self) -> Tuple[bool, Dict[str, object]]:
        pts = list(self.points)
        rises = self.required_rises
        if len(pts) < rises + 1:
            return False, {"reason": "not_enough_points", "points": [p.to_dict() for p in pts]}
        recent = pts[-(rises + 1) :]
        growths: List[float] = []
        for prev, cur in zip(recent[:-1], recent[1:]):
            if prev.flux <= 0:
                growths.append(0.0)
                continue
            growths.append((cur.flux - prev.flux) / prev.flux)
        all_rise = all(g > self.rise_ratio for g in growths)
        near_c = recent[-1].flux >= self.near_c_threshold
        triggered = all_rise and near_c
        return triggered, {
            "triggered": triggered,
            "near_c_threshold": self.near_c_threshold,
            "latest_flux": recent[-1].flux,
            "growths": growths,
            "points": [p.to_dict() for p in recent],
            "reason": "ok" if triggered else "condition_not_met",
        }


def _parse_time(raw: object) -> Optional[datetime]:
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt
