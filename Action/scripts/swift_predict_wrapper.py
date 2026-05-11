from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from typing import Any, Dict, Optional, Tuple

import requests


_THINK_BLOCK_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)


def normalize_images(items: Any) -> list[str]:
    if not isinstance(items, list):
        return []
    out: list[str] = []
    for item in items:
        if isinstance(item, str):
            s = item.strip()
            if s:
                out.append(s)
            continue
        if isinstance(item, dict):
            p = item.get("path") or item.get("image") or item.get("url")
            if isinstance(p, str) and p.strip():
                out.append(p.strip())
    return out


def _strip_think_block(text: str) -> str:
    return _THINK_BLOCK_RE.sub("", text or "")


def extract_strict_binary_label(text: str) -> Optional[int]:
    s = _strip_think_block(text).strip()
    if s in {"0", "1"}:
        return int(s)
    # Allow trailing final-answer line:
    # ...\n0
    # ...\n1
    m = re.search(r"(?:^|[\r\n])\s*([01])\s*$", s)
    if m:
        return int(m.group(1))
    # Fallback: pick the last standalone binary token.
    m2 = re.findall(r"(?:^|[^0-9])([01])(?:[^0-9]|$)", s)
    if m2:
        return int(m2[-1])
    return None


def normalize_api_base(api_base: str) -> str:
    base = api_base.rstrip("/")
    if base.endswith("/v1"):
        return base
    return f"{base}/v1"


def parse_label_and_prob(resp: Dict[str, Any], default_prob: float = 0.5) -> Tuple[int, float]:
    text = ""
    try:
        text = str(resp["choices"][0]["message"]["content"])
    except Exception:
        text = ""

    label_from_text = extract_strict_binary_label(text)

    p0 = None
    p1 = None
    try:
        lp_items = resp["choices"][0].get("logprobs", {}).get("content", [])
        for item in lp_items:
            token = str(item.get("token", "")).strip()
            logp = item.get("logprob")
            if logp is None:
                pass
            else:
                prob = math.exp(float(logp))
                if token == "0":
                    p0 = prob
                elif token == "1":
                    p1 = prob
            for cand in item.get("top_logprobs", []) or []:
                ctoken = str(cand.get("token", "")).strip()
                clogp = cand.get("logprob")
                if clogp is None:
                    continue
                cprob = math.exp(float(clogp))
                if ctoken == "0":
                    p0 = cprob
                elif ctoken == "1":
                    p1 = cprob
    except Exception:
        pass

    if label_from_text is None:
        if p0 is not None and p1 is not None:
            label_from_text = 1 if p1 >= p0 else 0
        elif p1 is not None:
            label_from_text = 1
        elif p0 is not None:
            label_from_text = 0
        else:
            label_from_text = 0

    if label_from_text == 1 and p1 is not None:
        return 1, p1
    if label_from_text == 0 and p0 is not None:
        return 0, p0
    return label_from_text, default_prob


def main() -> None:
    parser = argparse.ArgumentParser(description="Predict one FVLA sample via swift deploy API.")
    parser.add_argument("--api-base", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--model", default="jw-fvla-qwen3.5-9b")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--default-prob", type=float, default=0.5)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--strict-binary", action="store_true")
    args = parser.parse_args()

    raw = sys.stdin.read().strip()
    if not raw:
        raw = os.getenv("JW_FVLA_SAMPLE_JSON", "").strip()
    if not raw:
        raise SystemExit("empty stdin")
    sample = json.loads(raw)

    # Dry-run mode for quick chain test without deployed model.
    if args.dry_run:
        response = str(sample.get("response", "0")).strip()
        label = 1 if response == "1" else 0
        print(
            json.dumps(
                {
                    "label": label,
                    "prob": args.default_prob,
                    "raw_text": f"dry-run-from-response:{response}",
                    "raw_logprobs": {"p0": None, "p1": None},
                    "input_images_count": len(sample.get("images") or []),
                    "input_images_preview": (sample.get("images") or [])[:3],
                    "api_model": args.model,
                    "raw_response_json": {"mode": "dry_run", "response_field": response},
                },
                ensure_ascii=False,
            )
        )
        return

    query = str(sample.get("query", "")).strip()
    images = normalize_images(sample.get("images"))

    api_base = normalize_api_base(args.api_base)
    url = f"{api_base}/chat/completions"
    payload = {
        "model": args.model,
        "images": images,
        "messages": [
            {
                "role": "system",
                "content": "You are a strict binary classifier. Output exactly one character: 0 or 1. No explanation.",
            },
            {
                "role": "user",
                "content": query + "\nReturn exactly one character: 0 or 1 only.",
            },
        ],
        "max_tokens": 512,
        "temperature": 0.0,
        "logprobs": True,
        "top_logprobs": 5,
        "stream": False,
        "enable_thinking": False,
        "structured_outputs_regex": "[01]",
    }
    r = requests.post(
        url,
        headers={"accept": "application/json", "Content-Type": "application/json"},
        json=payload,
        timeout=args.timeout,
    )
    r.raise_for_status()
    resp = r.json()
    label, prob = parse_label_and_prob(resp, default_prob=args.default_prob)
    raw_text = ""
    try:
        raw_text = str(resp["choices"][0]["message"]["content"])
    except Exception:
        raw_text = ""

    p0 = None
    p1 = None
    try:
        lp_items = resp["choices"][0].get("logprobs", {}).get("content", [])
        for item in lp_items:
            token = str(item.get("token", "")).strip()
            logp = item.get("logprob")
            if logp is None:
                continue
            if token == "0":
                p0 = math.exp(float(logp))
            elif token == "1":
                p1 = math.exp(float(logp))
    except Exception:
        pass

    if args.strict_binary and extract_strict_binary_label(raw_text) is None:
        raise SystemExit(f"strict-binary failed: model output is not binary. raw={raw_text[:300]!r}")

    print(
        json.dumps(
            {
                "label": label,
                "prob": prob,
                "raw_text": raw_text,
                "raw_logprobs": {"p0": p0, "p1": p1},
                "input_images_count": len(images),
                "input_images_preview": images[:3],
                "api_model": args.model,
                "raw_response_json": resp,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()

