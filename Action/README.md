# JW-FVLA Action 部署说明

本文档仅保留两种常用部署方式：

1. `nohup` 后台运行（快速）
2. `systemd` 常驻服务（推荐，自动拉起）

---

## 一、nohup 部署（快速方式）

适合先跑通流程，命令简单。

### 1) 后台启动模型部署

```bash
nohup bash /data/shaomf/JW-FVLA/Action/scripts/start_swift_deploy.sh \
  > /data/shaomf/JW-FVLA/Action/scripts/start_swift_deploy.log 2>&1 & disown
```

### 2) 后台启动常驻智能体

```bash
nohup bash /data/shaomf/JW-FVLA/Action/scripts/run_daemon.sh \
  > /data/shaomf/JW-FVLA/Action/scripts/run_daemon.log 2>&1 & disown
```

### 3) 查看进程与日志

```bash
ps -ef | rg "swift deploy|run_daemon_loop.py"
tail -f /data/shaomf/JW-FVLA/Action/scripts/start_swift_deploy.log
tail -f /data/shaomf/JW-FVLA/Action/scripts/run_daemon.log
```

### 4) 停止进程

```bash
pkill -f "swift deploy"
pkill -f "run_daemon_loop.py"
```

---

## 二、systemd 部署（推荐方式）

适合长期运行，支持开机自启与异常自动拉起。

项目内服务文件：

- `deploy/systemd/jwfvla-deploy.service`：模型服务（`swift deploy`）
- `deploy/systemd/jwfvla-daemon.service`：常驻智能体（依赖 deploy 服务）

### 手动安装命令

```bash
sudo cp /data/shaomf/JW-FVLA/Action/deploy/systemd/jwfvla-deploy.service /etc/systemd/system/
sudo cp /data/shaomf/JW-FVLA/Action/deploy/systemd/jwfvla-daemon.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable jwfvla-deploy.service jwfvla-daemon.service
sudo systemctl restart jwfvla-deploy.service jwfvla-daemon.service
```

### 状态与日志

```bash
sudo systemctl status jwfvla-deploy.service
sudo systemctl status jwfvla-daemon.service
journalctl -u jwfvla-deploy.service -f
journalctl -u jwfvla-daemon.service -f
```

---

## 三、一键脚本（安装 + 重启 + 健康检查）

已提供脚本：

- `scripts/install_systemd_services.sh`
- `scripts/force_hourly_batch_once.sh`（立刻强制执行一轮小时批诊断，不等整点）

执行方式：

```bash
bash /data/shaomf/JW-FVLA/Action/scripts/install_systemd_services.sh
```

脚本会自动完成：

1. 复制 service 文件到 `/etc/systemd/system`
2. `daemon-reload`
3. `enable` + `restart` 两个服务
4. 输出服务状态
5. 检查接口 `http://127.0.0.1:8000/v1/models` 健康状态

强制小时批诊断：

```bash
bash /data/shaomf/JW-FVLA/Action/scripts/force_hourly_batch_once.sh
```

执行后会打印 `hourly_summary.json` 路径，并输出：

- `regions_total`
- `regions_filtered`
- `sample_region_ids`
- `errors`（若有）

---

## 四、systemd 验收清单（3步）

每次部署后，建议按下面 3 步做快速验收：

### 1) 检查服务状态

```bash
systemctl is-active jwfvla-deploy.service jwfvla-daemon.service
```

期望输出：两行都为 `active`。

### 2) 检查模型接口

```bash
python - <<'PY'
import requests
s = requests.Session()
s.trust_env = False
r = s.get('http://127.0.0.1:8000/v1/models', timeout=10)
print(r.status_code, r.text)
PY
```

期望输出：状态码 `200`，且包含 `jw-fvla-qwen3.5-9b`。

### 3) 检查“数据->推理”链路

```bash
bash /data/shaomf/JW-FVLA/Action/scripts/force_hourly_batch_once.sh
```

期望输出中包含：

- `samples_ready > 0`
- `scored > 0`（或 `scored_samples > 0`）
- `errors_count=0` 或有明确错误信息

如需查看落盘结果文件，可检查：

- `/data/shaomf/JW-FVLA/Action/data_runtime/<UTC日期>/<UTC小时>/sources/hourly_summary.json`
- `/data/shaomf/JW-FVLA/Action/data_runtime/<UTC日期>/<UTC小时>/sources/infer_summary.json`

---

## 五、常用环境变量

- `JW_FVLA_ENV`（默认 `JW-FVLA`）
- `JW_FVLA_DEPLOY_PORT`（默认 `8000`）
- `JW_FVLA_DEPLOY_BACKEND`（默认 `transformers`）
- `JW_FVLA_SERVED_MODEL_NAME`（默认 `jw-fvla-qwen3.5-9b`）
- `JW_FVLA_RUNTIME_DATA_DIR`（默认 `./data_runtime`）
- `JW_FVLA_HMI_FRAMES_PER_REGION`（默认 `30`）
- `JW_FVLA_HMI_LOOKBACK_IMAGE_COUNT`（默认 `30`）

如需调整，建议在 service 文件中通过 `Environment=` 设置并重启服务。

