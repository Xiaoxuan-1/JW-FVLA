# JW-FVLA

面向太阳耀斑预警的 **视觉–语言–行动（FVLA）** 研究代码库：在 **HMI 磁图序列 + 物理量提示** 上微调多模态大模型（Qwen3.5-9B + LoRA），并配套 **在线观测智能体（Action）**——拉取 SWPC/JSOC 数据、小时批推理、GOES 触发融合、工作/长期记忆与事后真值对齐反思。

---

## 仓库结构（概览）

| 路径 | 说明 |
|------|------|
| `dataset/` | 训练/验证/测试用 **JSONL** 及预处理脚本 |
| `dataset/pre-proces/` | **数据集制作**：CSV → JSONL、少数类几何增强 |
| `train/` | **Swift SFT** 训练脚本示例（LoRA、数据路径、输出目录） |
| `output/` | 训练产物（checkpoint、adapter 等） |
| `test/` | **Swift infer** 与指标脚本（`swift infer`、`eval_infer_jsonl.py`） |
| `Action/` | **常驻智能体**：数据管道、推理客户端、daemon、systemd、日志与反思 |

更细的 **模型与智能体部署** 见：`Action/README.md`。

---

## 环境与依赖（概要）

- **Conda 环境**：`JW-FVLA`（示例路径 `/opt/anaconda3/envs/JW-FVLA`）
- **训练 / 推理 / 部署**：基于 **MS-Swift**（`swift sft` / `swift infer` / `swift deploy`）
- **GPU**：训练与部署脚本中通过 `CUDA_VISIBLE_DEVICES` 指定
- **Action 智能体额外依赖**：`requests`、`imageio`、`numpy`；可选 `astropy`/`sunpy` 用于 HMI 裁剪精度

具体包版本以你当前环境为准；训练脚本参考 `train/v1_run_*.sh`。

---

## 数据集制作

1. **CSV → 30 帧序列 JSONL（主流程）**  
   - 文件：`dataset/pre-proces/dataset_labels_AB_sequence6h_png1000_physics4_prompt_Clevel_qwen.py`  
   - 作用：读取含 `flare_label`、图像路径等列的 CSV，按活动区分组、滑动 30 帧窗口，生成多模态 JSONL（`query` / `images` / `response`）。  
   - 使用前在脚本顶部配置 `CSV_PATH`、`OUTPUT_JSONL_PATH`、`IMAGE_PATH_PREFIX`。

2. **JSONL 少数类几何增强**  
   - 文件：`dataset/pre-proces/augment_jsonl_geometric_longtail.py`  
   - 作用：对标签不平衡的 JSONL 做增强，写出 `*_aug.jsonl`（可用命令行参数覆盖默认路径）。

成品数据示例：`dataset/solar_flare_dataset_png_Lat60_Lon60_Th1000_C1.0_1hr_{train,val,test}.jsonl` 等。

---

## 训练（SFT）

参考：`train/v1_run_copy1-1_0-1_sequence6h_png600_physics4_prompt_C_qwen3.5-9B_series.sh`

- 基座模型：`Qwen/Qwen3.5-9B`
- 数据：如 `dataset/..._train_aug.jsonl`
- 输出：`output/Qwen3.5-9B/` 下按 Swift 实验目录保存 checkpoint

按需修改脚本中的 GPU、batch、路径后再执行。

---

## 离线推理与指标

- **推理示例**：`test/v1_infer_qwen3.5-9B_ck*.sh`（内部为 `swift infer`，指定 `--adapters`、`--val_dataset`、`--result_path`）
- **从推理 JSONL 算指标**：`test/eval_infer_jsonl.py`（读取 `labels` 与模型 `response`，输出混淆与 F1 等）

---

## 在线智能体（Action）

功能概览：

- **数据**：SWPC（活动区、GOES X 射线、edited events）、JSOC HMI FITS；小时批生成区域样本并调用本地 **OpenAI 兼容 API**（`swift deploy`）推理。
- **控制回路**：预测 → 策略 → 安全校验 → 模拟执行 → **工作记忆**（`Action/logs/working_memory/*.jsonl`）。
- **复盘**：跨天将工作记忆汇总为 **长期记忆**（`Action/logs/long_term_memory.jsonl`），用 SWPC `edited_events` 做 **事后真值**（可配置等级与时间窗，如 C1.0 + 1h），并与预测对比生成经验；可选 DashScope 做 LLM 反思。
- **经验提示词**：`Action/agent/skills_experience.md`（融合决策时会引用）。

**部署与运维**（systemd、环境变量、健康检查、强制小时批）：请阅读 **`Action/README.md`**。

常用环境变量（节选，完整列表见 `Action/agent/config.py` 与 `Action/README.md`）：

| 变量 | 含义 |
|------|------|
| `JW_FVLA_API_BASE` | 推理 HTTP API，默认 `http://127.0.0.1:8000/v1` |
| `JW_FVLA_ACTION_LOG_DIR` | 智能体日志根目录 |
| `JW_FVLA_RUNTIME_DATA_DIR` | 在线数据落盘（HMI、SWPC dump 等） |
| `JW_FVLA_TRUTH_MIN_CLASS` / `JW_FVLA_TRUTH_HORIZON_HOURS` | 事后真值等级与时间窗 |
| `DASHSCOPE_API_KEY` | 可选，用于融合与 LLM 反思 |

---

## 模型服务（Swift Deploy）

启动脚本：`Action/scripts/start_swift_deploy.sh`  
默认监听 `127.0.0.1:8000`，服务名示例：`jw-fvla-qwen3.5-9b`。  
跨机访问需将 `--host` 改为 `0.0.0.0` 并配置防火墙（详见 `Action/README.md`）。

---

## 文档索引

| 文档 | 内容 |
|------|------|
| 本文件 `README.md` | 项目整体说明与目录导航 |
| `Action/README.md` | 智能体 + 模型部署、systemd、验收与排障 |
| `Action/demo/demo_report.md` | 演示报告示例（由 `replay_day.py` 等生成） |

---

## 引用与许可

请在论文或发布物中按各自许可与引用要求标注 JW-FVLA 。本 README 不替代各子模块内的专用说明。
