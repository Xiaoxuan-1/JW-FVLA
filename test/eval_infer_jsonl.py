#!/usr/bin/env python3
"""
从 Swift `infer` 输出的 JSONL 计算二分类指标，并写出与历史 `v1_infer_*.json` 一致结构的汇总 JSON。

每行 JSON 需含：
  - labels: 真值，字符串 \"0\" / \"1\"
  - response: 模型输出（可含 <redacted_thinking> 等前缀），解析末行或末位 0/1 作为预测类

指标定义与 sklearn `confusion_matrix(..., labels=[0,1]).ravel()` → tn,fp,fn,tp 及 binary F1(pos=1) 一致。
仅依赖标准库 + numpy（无 sklearn/scipy）。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Tuple


def _binary_confusion_counts(
    y_true: List[int], y_pred: List[int]
) -> Tuple[int, int, int, int]:
    """返回 tn, fp, fn, tp（与 sklearn 2x2、labels=[0,1]、ravel 顺序一致）。"""
    tp = fp = tn = fn = 0
    for t, p in zip(y_true, y_pred):
        ti, pi = int(t), int(p)
        if ti == 1 and pi == 1:
            tp += 1
        elif ti == 1 and pi == 0:
            fn += 1
        elif ti == 0 and pi == 1:
            fp += 1
        else:
            tn += 1
    return tn, fp, fn, tp


def calculate_metrics(y_true: List[int], y_pred: List[int]) -> Dict[str, float]:
    tn, fp, fn, tp = _binary_confusion_counts(y_true, y_pred)
    _tp = float(tp)
    _tn = float(tn)
    _fp = float(fp)
    _fn = float(fn)

    tpr = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    tnr = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    far = _fp / (_tp + _fp) if (_tp + _fp) > 0 else 0.0
    rec = tpr
    if prec + rec > 0:
        f1 = 2.0 * prec * rec / (prec + rec)
    else:
        f1 = 0.0

    denom_mcc = (_tp + _fp) * (_tp + _fn) * (_tn + _fp) * (_tn + _fn)
    mcc = (
        (_tp * _tn - _fp * _fn) / math.sqrt(denom_mcc) if denom_mcc > 0 else 0.0
    )

    return {
        "TPR": tpr,
        "TNR": tnr,
        "TSS": tpr + tnr - 1.0,
        "Precision": prec,
        "FAR": far,
        "F1": f1,
        "MCC": mcc,
    }


def parse_label_field(raw: Any) -> Optional[int]:
    if raw is None:
        return None
    s = str(raw).strip()
    if s in ("0", "1"):
        return int(s)
    try:
        v = float(s)
        return 1 if v >= 0.5 else 0
    except ValueError:
        return None


def parse_response_class(response: str) -> Optional[int]:
    if response is None:
        return None
    text = str(response)
    text = re.sub(
        r"<redacted_thinking>.*?</redacted_thinking>",
        "",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    tail = text.strip()
    if not tail:
        return None
    last_line = tail.splitlines()[-1].strip()
    if last_line in ("0", "1"):
        return int(last_line)
    if last_line and last_line[-1] in "01":
        return int(last_line[-1])
    for ch in reversed(tail):
        if ch in "01":
            return int(ch)
    return None


def load_jsonl(path: str) -> Tuple[List[int], List[int], int]:
    y_true: List[int] = []
    y_pred: List[int] = []
    invalid = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            lt = parse_label_field(row.get("labels"))
            if lt is None:
                continue
            pr = parse_response_class(row.get("response", ""))
            if pr is None:
                invalid += 1
                continue
            y_true.append(lt)
            y_pred.append(pr)
    return y_true, y_pred, invalid


def main() -> None:
    base = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="Swift infer JSONL → 指标 JSON")
    parser.add_argument(
        "--input",
        "-i",
        type=str,
        default=os.path.join(base, "v1_infer_qwen3.5-9B_ck600.jsonl"),
        help="推理结果 JSONL 路径",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default=None,
        help="汇总 JSON 输出路径（默认同名 .json）",
    )
    args = parser.parse_args()
    inp = os.path.abspath(args.input)
    out = args.output
    if out is None:
        root, ext = os.path.splitext(inp)
        out = root + ".json" if ext.lower() == ".jsonl" else inp + ".metrics.json"
    out = os.path.abspath(out)

    y_true, y_pred, invalid_n = load_jsonl(inp)
    n = len(y_true)
    if n == 0:
        raise SystemExit("无有效样本：检查 JSONL 是否含 labels 与可解析的 response。")

    acc = sum(int(p) == int(t) for p, t in zip(y_pred, y_true)) / n
    m = calculate_metrics(y_true, y_pred)
    tn, fp, fn, tp = _binary_confusion_counts(y_true, y_pred)

    report: Dict[str, Any] = {
        "input_path": inp,
        "num_classes": 2,
        "samples": n,
        "invalid_pred_parse": invalid_n,
        "accuracy": acc,
        "metrics": {k: float(m[k]) for k in m},
        "confusion": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
    }

    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print("写入:", out)
    print("samples:", n, "invalid_pred_parse:", invalid_n)
    print("accuracy:", acc)
    print("metrics:", json.dumps(m, indent=2))


if __name__ == "__main__":
    main()
