"""
对 JSONL 中「少数类」样本做几何增强并写出新 JSONL。

约定（与当前工程生成脚本一致）：
每行 JSON 至少含字段：query, response, images（图像路径列表，可为相对或绝对路径）。
相对路径的公共根目录由该行 images 列表推断，无需再指定 --image-base-dir。

增强方式（对一条样本内**所有**图像施加**同一种**变换，保持时间序列一致）：
  - hflip：左右翻转
  - vflip：上下翻转
  - rot180：旋转 180°

增强图目录结构（与原始数据一致，按活动区号分文件夹，保留原文件名）：
  {aug_image_root}/hflip|vflip|rot180/<活动区号>/ARxxxx_YYYYMMDD_HHMMSS.png

标签为二分类字符 \"0\"/\"1\"（与训练一致；历史 A/B 会映射为 1/0）。
默认对 **1（正类/耀斑）** 做增强（长尾少数类）；也可用 --minority auto 按计数取少者，或 --minority 0。

对 **真实条数较多** 的一类做随机下采样：默认每条以概率 1/4 保留（期望「4 选 1」），与少数类增强配合使两类数量更接近；可用 --majority-keep-prob / --seed 调整。

依赖：Pillow（pip install Pillow）

示例：
  python dataset/pre-proces/augment_jsonl_geometric_longtail.py \\
    --input-jsonl train.jsonl \\
    --output-jsonl train_aug.jsonl \\
    --aug-image-root /path/to/aug_images
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import random
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from PIL import Image
from tqdm import tqdm

AugFn = Callable[[Image.Image], Image.Image]


def infer_image_base_dir(images: List[str]) -> str:
    """由单行 images 推断相对路径的公共前缀目录；全为绝对路径时返回空串。"""
    paths = [os.path.normpath(str(p).strip()) for p in (images or []) if str(p).strip()]
    if not paths:
        return ""
    if all(os.path.isabs(p) for p in paths):
        return ""
    parent0 = os.path.dirname(paths[0])
    if parent0 and all(os.path.dirname(p) == parent0 for p in paths):
        return parent0
    try:
        return os.path.commonpath(paths)
    except ValueError:
        return ""


def resolve_path(path: str, base_dir: str) -> str:
    p = path.strip()
    if not p:
        return p
    q = os.path.normpath(p)
    if os.path.isabs(q):
        return q
    if base_dir:
        base_n = os.path.normpath(base_dir)
        if q == base_n or q.startswith(base_n + os.sep):
            return q
        return os.path.normpath(os.path.join(base_n, q))
    return q


def open_image(path: str) -> Image.Image:
    im = Image.open(path)
    return im.convert("RGB") if im.mode not in ("RGB", "RGBA") else im


def aug_hflip(im: Image.Image) -> Image.Image:
    return im.transpose(Image.FLIP_LEFT_RIGHT)


def aug_vflip(im: Image.Image) -> Image.Image:
    return im.transpose(Image.FLIP_TOP_BOTTOM)


def aug_rot180(im: Image.Image) -> Image.Image:
    return im.transpose(Image.ROTATE_180)


AUG_REGISTRY: Dict[str, AugFn] = {
    "hflip": aug_hflip,
    "vflip": aug_vflip,
    "rot180": aug_rot180,
}

_AR_FILENAME_RE = re.compile(r"^AR(\d+)_", re.IGNORECASE)


def active_region_id_from_src_path(src_abs: str) -> str:
    """活动区号：优先取源文件父目录名（纯数字，如 .../1153/AR1153_*.png）；否则从文件名 AR数字_ 解析。"""
    norm = os.path.normpath(src_abs)
    base = os.path.basename(norm)
    parent = os.path.basename(os.path.dirname(norm))
    if parent.isdigit():
        return parent
    m = _AR_FILENAME_RE.match(base)
    if m:
        return m.group(1)
    return "unknown"


def dest_path_for_aug(src_abs: str, aug_root: str, aug_tag: str) -> str:
    """{aug_root}/{aug_tag}/{活动区号}/<与源文件相同的文件名>。"""
    ar_id = active_region_id_from_src_path(src_abs)
    basename = os.path.basename(src_abs) or f"frame{os.path.splitext(src_abs)[1] or '.png'}"
    return os.path.join(aug_root, aug_tag, ar_id, basename)


def process_one_record(
    record: Dict[str, Any],
    aug_tag: str,
    aug_fn: AugFn,
    aug_image_root: str,
    copy_on_skip: bool,
) -> Dict[str, Any] | None:
    images_in: List[str] = record.get("images") or []
    if not images_in:
        return None

    image_base_dir = infer_image_base_dir(images_in)
    new_paths: List[str] = []

    for rel_or_abs in images_in:
        src = resolve_path(rel_or_abs, image_base_dir)
        out_abs = dest_path_for_aug(src, aug_image_root, aug_tag)
        if os.path.isfile(out_abs):
            new_paths.append(out_abs)
            continue

        if not os.path.isfile(src):
            if copy_on_skip:
                return None
            raise FileNotFoundError(f"找不到图像: {src}")

        os.makedirs(os.path.dirname(out_abs), exist_ok=True)
        im = open_image(src)
        im_aug = aug_fn(im)
        im_aug.save(out_abs)

        # JSONL 里写绝对路径便于训练读取
        new_paths.append(out_abs)

    out = dict(record)
    out["images"] = new_paths
    # 可选：标记来源，便于排查
    out["_aug"] = aug_tag
    return out


def _aug_worker(
    job: Tuple[int, int, Dict[str, Any], str, str, bool],
) -> Tuple[int, int, Optional[Dict[str, Any]], Optional[str]]:
    """子进程任务：(kept 行下标, 该行内 aug 下标, record, tag, aug_root, copy_on_skip)。"""
    line_i, tag_i, rec, tag, aug_image_root, copy_on_skip = job
    try:
        aug_rec = process_one_record(
            rec, tag, AUG_REGISTRY[tag], aug_image_root, copy_on_skip
        )
        return line_i, tag_i, aug_rec, None
    except FileNotFoundError as e:
        return line_i, tag_i, None, str(e)


def normalize_label(resp: str) -> str:
    """统一为 JSONL 用的 \"0\" 或 \"1\"；A→1、B→0。"""
    s = str(resp).strip()
    u = s.upper()
    if u == "A" or s in ("1", "1.0", "True", "true"):
        return "1"
    if u == "B" or s in ("0", "0.0", "False", "false", ""):
        return "0"
    try:
        v = float(s)
        return "1" if v >= 0.5 else "0"
    except ValueError:
        return s[:1] if s else "?"


def count_labels(path: str) -> Tuple[Dict[str, int], int]:
    counts: Dict[str, int] = {}
    n = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            n += 1
            r = normalize_label(json.loads(line).get("response", ""))
            counts[r] = counts.get(r, 0) + 1
    return counts, n


def pick_minority(counts: Dict[str, int]) -> str:
    """按条数取少数类；条数相同时约定1 为少数类（与业务一致）。"""
    c0, c1 = counts.get("0", 0), counts.get("1", 0)
    if c1 < c0:
        return "1"
    if c0 < c1:
        return "0"
    return "1"


def pick_majority_label(counts: Dict[str, int]) -> Optional[str]:
    """条数严格较多者为多数类；持平则不做下采样。"""
    c0, c1 = counts.get("0", 0), counts.get("1", 0)
    if c0 > c1:
        return "0"
    if c1 > c0:
        return "1"
    return None


def main() -> None:
    p = argparse.ArgumentParser(description="JSONL 少数类几何增强")
    p.add_argument(
        "--input-jsonl",
        default="/data/shaomf/JW-FVLA/dataset/solar_flare_dataset_png_Lat60_Lon60_Th1000_C1.0_1hr_train.jsonl",
        help="输入 JSONL（可省略则使用默认训练集路径）",
    )
    p.add_argument(
        "--output-jsonl",
        default="/data/shaomf/JW-FVLA/dataset/solar_flare_dataset_png_Lat60_Lon60_Th1000_C1.0_1hr_train_aug.jsonl",
        help="输出 JSONL（可省略则使用默认路径）",
    )
    p.add_argument(
        "--aug-image-root",
        default="/data/shaomf/JW-FVLA/dataset/aug_images",
        help="增强图保存根目录（可省略则使用默认路径）",
    )
    p.add_argument(
        "--minority",
        choices=("auto", "0", "1"),
        default="1",
        help="对哪一类做增强；默认 1（少数类/正类）；auto 按 0/1 计数取少者（持平时视为 1）",
    )
    p.add_argument(
        "--aug-modes",
        default="hflip,vflip,rot180",
        help="逗号分隔：hflip,vflip,rot180",
    )
    p.add_argument(
        "--fail-on-missing-image",
        action="store_true",
        help="缺图则报错退出；否则跳过该条增强",
    )
    p.add_argument(
        "--majority-keep-prob",
        type=float,
        default=0.25,
        help="多数类随机下采样保留概率（默认 1/4，即「4 选 1」期望比例）；设为 1 表示不减少多数类",
    )
    p.add_argument(
        "--seed",
        type=int,
        default=42,
        help="随机种子，便于复现多数类下采样结果",
    )
    p.add_argument(
        "--workers",
        type=int,
        default=64,
        help="增强阶段进程数；0 表示使用 CPU 核数（至少为 1）",
    )
    p.add_argument(
        "--chunksize",
        type=int,
        default=0,
        help="multiprocessing.Pool.imap 的 chunksize：每批连续任务数，略大可减少进程间通信；"
        "0 表示自动（约 len(任务)/(workers×8)，至少为 1）。与训练 batch_size 不同，不合并多条样本计算",
    )
    args = p.parse_args()

    modes = [m.strip() for m in args.aug_modes.split(",") if m.strip()]
    for m in modes:
        if m not in AUG_REGISTRY:
            raise SystemExit(f"未知 aug 模式: {m}，可选 {list(AUG_REGISTRY)}")

    if not (0.0 <= args.majority_keep_prob <= 1.0):
        raise SystemExit("--majority-keep-prob 须在 [0, 1] 内")

    counts, _ = count_labels(args.input_jsonl)
    if args.minority == "auto":
        minority = pick_minority(counts)
    else:
        minority = args.minority

    majority_sub = pick_majority_label(counts)
    if (
        majority_sub is not None
        and majority_sub == minority
        and args.majority_keep_prob < 1.0
    ):
        print(
            "警告: --minority 与真实多数类标签相同，跳过多数类下采样以避免与增强目标冲突。"
        )
        majority_sub = None

    if args.seed is not None:
        random.seed(args.seed)

    print("标签计数:", counts)
    print("少数类（将做几何增强）:", minority)
    if majority_sub is not None and args.majority_keep_prob < 1.0:
        print(
            f"多数类（将随机下采样）: {majority_sub}，保留概率={args.majority_keep_prob}（默认期望约「4 选 1」）"
        )
    elif args.majority_keep_prob >= 1.0:
        print("多数类下采样已关闭（--majority-keep-prob>=1）。")

    os.makedirs(os.path.dirname(os.path.abspath(args.output_jsonl)) or ".", exist_ok=True)
    os.makedirs(args.aug_image_root, exist_ok=True)

    n_workers = args.workers if args.workers > 0 else max(1, (os.cpu_count() or 1))

    n_in = n_aug = n_skip = 0
    n_maj_seen = n_maj_kept = 0
    # 保留下采样后的行顺序：(record, 要跑的 aug 模式列表)
    kept: List[Tuple[Dict[str, Any], List[str]]] = []

    with open(args.input_jsonl, encoding="utf-8") as fin:
        for line in tqdm(fin, desc="读取并筛选", unit="行"):
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            n_in += 1
            lab = normalize_label(rec.get("response", ""))

            do_sub = (
                majority_sub is not None
                and lab == majority_sub
                and args.majority_keep_prob < 1.0
            )
            if do_sub:
                n_maj_seen += 1
                if random.random() >= args.majority_keep_prob:
                    continue
                n_maj_kept += 1

            tags = list(modes) if lab == minority else []
            kept.append((rec, tags))

    jobs: List[Tuple[int, int, Dict[str, Any], str, str, bool]] = []
    copy_on_skip = not args.fail_on_missing_image
    for i, (rec, tags) in enumerate(kept):
        for j, tag in enumerate(tags):
            jobs.append((i, j, rec, tag, args.aug_image_root, copy_on_skip))

    aug_by_ij: Dict[Tuple[int, int], Optional[Dict[str, Any]]] = {}
    if jobs:
        if args.chunksize > 0:
            chunksize = max(1, args.chunksize)
        else:
            chunksize = max(1, len(jobs) // (n_workers * 8) or 1)
        print(
            f"增强进程数: {n_workers}，待增强任务数: {len(jobs)}，imap chunksize: {chunksize}"
        )
        with mp.Pool(processes=n_workers) as pool:
            for line_i, tag_i, aug_rec, err in tqdm(
                pool.imap(_aug_worker, jobs, chunksize=chunksize),
                total=len(jobs),
                desc="几何增强",
                unit="任务",
            ):
                if err and args.fail_on_missing_image:
                    raise SystemExit(err)
                aug_by_ij[(line_i, tag_i)] = None if err else aug_rec
    else:
        print(f"增强进程数: {n_workers}，待增强任务数: 0（跳过 Pool）")

    with open(args.output_jsonl, "w", encoding="utf-8") as fout:
        for i, (rec, tags) in enumerate(kept):
            fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
            for j, _tag in enumerate(tags):
                aug_rec = aug_by_ij.get((i, j))
                if aug_rec is None:
                    n_skip += 1
                    continue
                fout.write(json.dumps(aug_rec, ensure_ascii=False) + "\n")
                n_aug += 1

    print(f"读完行数: {n_in}, 保留下采样后行数: {len(kept)}, 写出增强行数: {n_aug}, 跳过(缺图等): {n_skip}")
    if n_maj_seen:
        print(
            f"多数类下采样: 见到 {n_maj_seen} 条，保留 {n_maj_kept} 条 "
            f"（实际保留率 {n_maj_kept / n_maj_seen:.4f}）"
        )
    print("完成。")


if __name__ == "__main__":
    main()
