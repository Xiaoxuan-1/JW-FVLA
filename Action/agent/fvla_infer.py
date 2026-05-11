from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import requests

_THINK_BLOCK_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)


@dataclass
class RegionInferResult:
    sample_id: str
    region_id: str
    label: int
    prob: float
    raw_text: str
    raw: Dict[str, Any]
    error: str = ""

    def to_prediction_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "prob": self.prob,
            "source": "jw-fvla-hourly-batch",
            "raw": {
                "raw_text": self.raw_text,
                "region_id": self.region_id,
                "error": self.error,
            },
        }


def _normalize_api_base(api_base: str) -> str:
    base = api_base.rstrip("/")
    if base.endswith("/v1"):
        return base
    return f"{base}/v1"


def _parse_label_from_text(text: str) -> Optional[int]:
    s = _THINK_BLOCK_RE.sub("", text or "").strip()
    if s in {"0", "1"}:
        return int(s)
    # fallback for A/B style
    up = s.upper()
    if up.startswith("A"):
        return 1
    if up.startswith("B"):
        return 0
    # scan trailing token
    for token in ("\n1", "\n0", "\nA", "\nB"):
        if token in up:
            if token.endswith("1") or token.endswith("A"):
                return 1
            return 0
    m = re.findall(r"(?:^|[^0-9])([01])(?:[^0-9]|$)", s)
    if m:
        return int(m[-1])
    return None


def _extract_logprobs(resp: Dict[str, Any]) -> Tuple[Optional[float], Optional[float]]:
    p0 = None
    p1 = None
    try:
        items = resp["choices"][0].get("logprobs", {}).get("content", [])
        for item in items:
            token = str(item.get("token", "")).strip().upper()
            logp = item.get("logprob")
            if logp is not None:
                prob = math.exp(float(logp))
                if token in {"0", "B"}:
                    p0 = prob
                elif token in {"1", "A"}:
                    p1 = prob

            for cand in item.get("top_logprobs", []) or []:
                ctoken = str(cand.get("token", "")).strip().upper()
                clogp = cand.get("logprob")
                if clogp is None:
                    continue
                cprob = math.exp(float(clogp))
                if ctoken in {"0", "B"}:
                    p0 = cprob
                elif ctoken in {"1", "A"}:
                    p1 = cprob
    except Exception:
        pass
    return p0, p1


def parse_label_and_prob(resp: Dict[str, Any], default_prob: float = 0.5) -> Tuple[int, float, str]:
    raw_text = ""
    try:
        raw_text = str(resp["choices"][0]["message"]["content"])
    except Exception:
        raw_text = ""
    label = _parse_label_from_text(raw_text)
    p0, p1 = _extract_logprobs(resp)
    if label is None:
        if p0 is not None and p1 is not None:
            label = 1 if p1 >= p0 else 0
        elif p1 is not None:
            label = 1
        elif p0 is not None:
            label = 0
        else:
            label = 0

    if label == 1 and p1 is not None:
        return 1, p1, raw_text
    if label == 0 and p0 is not None:
        return 0, p0, raw_text
    return label, default_prob, raw_text


def infer_one_region(
    *,
    api_base: str,
    model: str,
    sample: Dict[str, Any],
    timeout_s: int = 300,
) -> RegionInferResult:
    images = _normalize_images(sample.get("images") or [])
    query = str(sample.get("query") or "")
    payload = {
        "model": model,
        "images": images,
        "messages": [
            {
                "role": "system",
                "content": "You are a strict binary classifier. Output one token only: 0 or 1.",
            },
            {
                "role": "user",
                "content": query + "\nOutput exactly one token: 0 or 1.",
            },
        ],
        "max_tokens": 64,
        "temperature": 0.0,
        "logprobs": True,
        "top_logprobs": 5,
        "stream": False,
        "enable_thinking": False,
    }

    url = f"{_normalize_api_base(api_base)}/chat/completions"
    sample_id = str(sample.get("sample_id", "unknown"))
    region_id = str(sample.get("metadata", {}).get("region_id") or sample.get("region_id") or "N/A")
    try:
        r = requests.post(
            url,
            headers={"accept": "application/json", "Content-Type": "application/json"},
            json=payload,
            timeout=timeout_s,
        )
        r.raise_for_status()
        resp = r.json()
        label, prob, raw_text = parse_label_and_prob(resp)
        return RegionInferResult(
            sample_id=sample_id,
            region_id=region_id,
            label=label,
            prob=max(0.0, min(prob, 1.0)),
            raw_text=raw_text,
            raw=resp,
        )
    except Exception as ex:
        return RegionInferResult(
            sample_id=sample_id,
            region_id=region_id,
            label=0,
            prob=0.5,
            raw_text="",
            raw={},
            error=str(ex),
        )


def _normalize_images(images: List[Any]) -> List[str]:
    out: List[str] = []
    for item in images:
        if isinstance(item, str):
            if item.strip():
                out.append(item.strip())
            continue
        if isinstance(item, dict):
            p = item.get("path") or item.get("image") or item.get("url")
            if isinstance(p, str) and p.strip():
                out.append(p.strip())
    return out


def infer_regions_batch(
    *,
    api_base: str,
    model: str,
    samples: List[Dict[str, Any]],
    timeout_s: int = 300,
) -> List[RegionInferResult]:
    out: List[RegionInferResult] = []
    for sample in samples:
        s = dict(sample)
        md = dict(s.get("metadata") or {})
        if "region_id" not in md and s.get("region_id"):
            md["region_id"] = s.get("region_id")
        s["metadata"] = md
        out.append(
            infer_one_region(
                api_base=api_base,
                model=model,
                sample=s,
                timeout_s=timeout_s,
            )
        )
    return out
