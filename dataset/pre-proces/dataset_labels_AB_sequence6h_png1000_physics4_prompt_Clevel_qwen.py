"""
从 CSV 生成30 帧序列的 JSONL 多模态训练数据。

CSV 文件头（第一行）与列索引对应关系示例：
  Gradient mean ... Total unsigned flux | flare_label | flare_class | image_filename | image_path
  row[0..28]  : 29 个物理特征（含 NL length=row[7], Total unsigned flux=row[28]）
  row[29]     : flare_label（CSV 常为 0/1；JSONL 的 response 同为字符 \"0\"/\"1\"）
  row[30]     : flare_class（本脚本不使用）
  row[31]     : image_filename（组内排序；活动区 ID 从文件名 ARxxxx_... 解析）
  row[32]     : image_path，与 row[-1] 相同；可为相对路径如 ./3848/AR3848_*.png，配合 IMAGE_PATH_PREFIX

每行至少 33 列（索引 0..32）。样例：
  ...,6974294.000,0,0,AR3848_20241003_163600.png,./3848/AR3848_20241003_163600.png

序列规则：
  - 同一序列内 30 帧必须属于同一活动区（AR），按路径/文件名排序保证时间顺序。
  - 序列级标签仅由「最后一帧」的 flare_label 决定（监督信号）；提示词侧重整条序列演化。
  - 滑动：末帧标签为 1 时步长 1；末帧为 0 时步长 30（缓解长尾）。
"""
from __future__ import annotations

import csv
import json
import os
from typing import Any, Iterator, List, Tuple

from tqdm import tqdm

# ---------------------------------------------------------------------------
# 路径请手动填写：留空则需在运行前赋值，否则脚本会在 main 里报错提示。
# ---------------------------------------------------------------------------
CSV_PATH: str = "/data/shaomf/JW-FVLA/dataset/pre-proces/solar_flare_dataset_png_Lat60_Lon60_Th1000_C1.0_1hr_train.csv"
OUTPUT_JSONL_PATH: str = "/data/shaomf/JW-FVLA/dataset/solar_flare_dataset_png_Lat60_Lon60_Th1000_C1.0_1hr_train.jsonl"
# 若 CSV 中图像路径为相对路径，填写根目录；完整绝对路径时可留空 ""
IMAGE_PATH_PREFIX: str = "/data/Datasets/JW-FD/png_600_Th1000/"

# 与当前 DRYAD 风格 CSV 一致：首行为英文列名
CSV_HAS_HEADER: bool = True
SEQ_LEN: int = 30

QUERY_BASE = (
    "Given a set of 30 magnetograms of the same solar active region in time order, "
    "please analyze the sequence step by step and, based on how the full sequence "
    "evolves over time, determine whether a flare eruption is occurring. "
    "Step 1: Analyze key features of each magnetogram. "
    "Step 2: Compare the sequence for dynamic changes using the given physical "
    "parameters (gradient mean, total unsigned flux, NL length, NL fragment count) "
    "and their relation to flare activity. "
    "Step 3: Relate changes to typical flare evolution. "
    "Step 4: Summarize your conclusions and give exactly one binary label: "
    "1 if a flare eruption is occurring, 0 if there is no flare eruption. "
)
QUERY_FRAME = "<image>The physical parameters: {}"
QUERY_SUFFIX = (
    " Return exactly one character: '1' or '0' only. "
)


def ar_key(row: List[str]) -> str:
    """从 image_filename（row[31]）解析活动区标识，与路径列无关；要求同序列内该键一致。"""
    fn = (row[31] if len(row) > 31 else "").strip()
    base = os.path.basename(fn)
    if "_" in base:
        return base.split("_", 1)[0]
    return base or "__missing_filename__"


def time_sort_key(row: List[str]) -> Tuple[str, str]:
    """组内时间顺序：优先文件名，其次完整路径字符串。"""
    fn = row[31].strip() if len(row) > 31 else ""
    path = row[-1].strip() if row else ""
    return (fn, path)


def parse_frame_label(cell: str) -> str:
    """
    将 CSV 中 flare_label（row[29]）转为 JSONL response：字符 \"1\" 或 \"0\"。
    支持 0/1、True/False；历史数据若写 A/B 则 A→1、B→0。
    """
    s = str(cell).strip()
    u = s.upper()
    if u == "A" or s in ("1", "1.0", "True", "true"):
        return "1"
    if u == "B" or s in ("0", "0.0", "False", "false", ""):
        return "0"
    try:
        v = float(s)
        return "1" if v >= 0.5 else "0"
    except ValueError:
        return "0"


def resolve_image_path(row: List[str]) -> str:
    """使用 row[-1]（与 row[32] 相同）作为图像路径，可选前缀。"""
    raw = (row[-1] if row else "").strip()
    if not raw:
        return ""
    if IMAGE_PATH_PREFIX and not os.path.isabs(raw):
        return os.path.normpath(os.path.join(IMAGE_PATH_PREFIX, raw))
    return raw


def format_physic_text(row: List[str]) -> str:
    """四类物理量：Gradient mean, Total unsigned flux, NL length, NL no. fragments。"""
    gm = "{:.3f}".format(float(row[0]))
    nll = "{:.3f}".format(float(row[7]))
    nlf = "{:.3f}".format(float(row[8]))
    tuf = "{:.3f}".format(float(row[28]))
    return (
        "Gradient mean: {}, Total unsigned flux: {} Wb, "
        "NL length: {} pixel, NL no. fragments: {}"
    ).format(gm, tuf, nll, nlf)


def build_query(physic_lines: List[str]) -> str:
    parts = [QUERY_BASE]
    parts.extend(QUERY_FRAME.format(p) for p in physic_lines)
    parts.append(QUERY_SUFFIX)
    return "".join(parts)


def read_rows(csv_path: str) -> List[List[str]]:
    with open(csv_path, mode="r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        rows = list(reader)
    if CSV_HAS_HEADER and rows:
        rows = rows[1:]
    out: List[List[str]] = []
    for i, row in enumerate(rows):
        if len(row) < 33:
            continue
        out.append(row)
    return out


def group_rows_by_ar_sorted(rows: List[List[str]]) -> List[List[List[str]]]:
    """按 AR 分组；组内按时间键排序。保证仅同 AR 会进入同一列表。"""
    by_ar: dict[str, List[List[str]]] = {}
    for row in rows:
        k = ar_key(row)
        by_ar.setdefault(k, []).append(row)
    groups: List[List[List[str]]] = []
    for _k, grp in sorted(by_ar.items(), key=lambda x: x[0]):
        grp.sort(key=time_sort_key)
        groups.append(grp)
    return groups


def iter_sequences(
    ar_rows: List[List[str]],
) -> Iterator[Tuple[List[List[str]], str]]:
    """
    在同一 AR 的已排序行上滑动30 帧窗口。
    序列标签 = 最后一帧 flare_label 映射得到的 \"1\" 或 \"0\"。
    步长：末帧为 1 -> 1；末帧为 0 -> 30。
    """
    n = len(ar_rows)
    i = 0
    while i + SEQ_LEN <= n:
        window = ar_rows[i : i + SEQ_LEN]
        first_key = ar_key(window[0])
        if not all(ar_key(r) == first_key for r in window):
            raise ValueError("序列内出现不同活动区，数据或排序有误。")
        seq_label = parse_frame_label(window[-1][29])
        yield window, seq_label
        if seq_label == "1":
            i += 1
        else:
            i += SEQ_LEN


def write_jsonl_line(
    window: List[List[str]],
    seq_label: str,
    file_handle: Any,
) -> None:
    images: List[str] = []
    physic_lines: List[str] = []
    for row in window:
        images.append(resolve_image_path(row))
        physic_lines.append(format_physic_text(row))

    response = seq_label
    record = {
        "query": build_query(physic_lines),
        "response": response,
        "history": [],
        "images": images,
    }
    file_handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    if not CSV_PATH or not OUTPUT_JSONL_PATH:
        raise SystemExit(
            "请先在脚本顶部填写 CSV_PATH 与 OUTPUT_JSONL_PATH（当前为空）。"
        )

    rows = read_rows(CSV_PATH)
    groups = group_rows_by_ar_sorted(rows)

    count_1 = 0
    count_0 = 0
    n_seq = 0

    with open(OUTPUT_JSONL_PATH, "w", encoding="utf-8") as f:
        for grp in tqdm(groups, desc="活动区"):
            for window, seq_label in iter_sequences(grp):
                write_jsonl_line(window, seq_label, f)
                n_seq += 1
                if seq_label == "1":
                    count_1 += 1
                else:
                    count_0 += 1

    print(f"共写入序列条数: {n_seq}")
    print(f"序列标签为 1 的数量: {count_1}")
    print(f"序列标签为 0 的数量: {count_0}")
    print("数据集生成完毕。")


if __name__ == "__main__":
    main()
