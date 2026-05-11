from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

import requests

EDITED_EVENTS_URL = "https://services.swpc.noaa.gov/json/edited_events.json"

_CLASS_RE = re.compile(r"^\s*([ABCMX])\s*([0-9]+(?:\.[0-9]+)?)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class XrayEvent:
    begin_utc: datetime
    region: int
    class_letter: str
    class_value: float
    raw: Dict[str, Any]

    @property
    def class_rank(self) -> float:
        # Order A < B < C < M < X, then multiply by value.
        scale = {"A": 1.0, "B": 10.0, "C": 100.0, "M": 1000.0, "X": 10000.0}
        return scale.get(self.class_letter.upper(), 0.0) * float(self.class_value)

    @property
    def class_text(self) -> str:
        return f"{self.class_letter.upper()}{self.class_value:g}"


def _parse_iso_utc(s: object) -> Optional[datetime]:
    if s is None:
        return None
    t = str(s).strip()
    if not t:
        return None
    # SWPC edited_events uses naive ISO strings like "2026-04-13T18:05:00".
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_xray_class(s: object) -> Optional[Tuple[str, float]]:
    if s is None:
        return None
    m = _CLASS_RE.match(str(s).strip().upper())
    if not m:
        return None
    letter = m.group(1).upper()
    try:
        value = float(m.group(2))
    except ValueError:
        return None
    return letter, value


def load_edited_events(timeout_s: int = 30) -> List[Dict[str, Any]]:
    r = requests.get(EDITED_EVENTS_URL, timeout=timeout_s)
    r.raise_for_status()
    j = r.json()
    if not isinstance(j, list):
        return []
    return j


def extract_xra_events(rows: Iterable[Dict[str, Any]]) -> List[XrayEvent]:
    out: List[XrayEvent] = []
    for row in rows:
        if str(row.get("type") or "").strip().upper() != "XRA":
            continue
        region_raw = row.get("region")
        try:
            region = int(region_raw)
        except (TypeError, ValueError):
            continue
        begin = _parse_iso_utc(row.get("begin_datetime"))
        if begin is None:
            continue
        cls = _parse_xray_class(row.get("particulars1"))
        if cls is None:
            continue
        letter, value = cls
        out.append(
            XrayEvent(
                begin_utc=begin,
                region=region,
                class_letter=letter,
                class_value=value,
                raw=dict(row),
            )
        )
    out.sort(key=lambda e: e.begin_utc)
    return out


def class_threshold_rank(threshold: str) -> float:
    cls = _parse_xray_class(threshold)
    if cls is None:
        return 0.0
    letter, value = cls
    scale = {"A": 1.0, "B": 10.0, "C": 100.0, "M": 1000.0, "X": 10000.0}
    return scale.get(letter.upper(), 0.0) * float(value)


def occurred_within(
    *,
    events: List[XrayEvent],
    region: int,
    start_utc: datetime,
    horizon: timedelta,
    min_class: str = "C1.0",
) -> Tuple[bool, Optional[XrayEvent]]:
    """Return whether >=min_class XRA occurred in (start_utc, start_utc+horizon]."""
    min_rank = class_threshold_rank(min_class)
    end_utc = start_utc + horizon
    best: Optional[XrayEvent] = None
    for e in events:
        if e.region != int(region):
            continue
        if not (start_utc < e.begin_utc <= end_utc):
            continue
        if e.class_rank < min_rank:
            continue
        if best is None or e.class_rank > best.class_rank:
            best = e
    return (best is not None), best

