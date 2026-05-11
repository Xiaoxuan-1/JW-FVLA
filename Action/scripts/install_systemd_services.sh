#!/usr/bin/env bash
set -Eeuo pipefail

ACTION_ROOT="/data/shaomf/JW-FVLA/Action"
SYSTEMD_DIR="/etc/systemd/system"

DEPLOY_SRC="${ACTION_ROOT}/deploy/systemd/jwfvla-deploy.service"
DAEMON_SRC="${ACTION_ROOT}/deploy/systemd/jwfvla-daemon.service"

print_recent_logs() {
  local unit="$1"
  echo "---- ${unit} recent logs ----"
  journalctl -u "${unit}" -n 80 --no-pager || true
}

on_error() {
  local code="$1"
  local line="$2"
  echo "[错误] 脚本在第 ${line} 行失败，退出码 ${code}"
  echo "[诊断] 当前服务状态："
  systemctl --no-pager --full status jwfvla-deploy.service jwfvla-daemon.service || true
  print_recent_logs jwfvla-deploy.service
  print_recent_logs jwfvla-daemon.service
  exit "${code}"
}

trap 'on_error $? $LINENO' ERR

if [[ ! -f "${DEPLOY_SRC}" ]]; then
  echo "[错误] 未找到服务文件: ${DEPLOY_SRC}"
  exit 1
fi

if [[ ! -f "${DAEMON_SRC}" ]]; then
  echo "[错误] 未找到服务文件: ${DAEMON_SRC}"
  exit 1
fi

if [[ "${EUID}" -ne 0 ]]; then
  echo "[提示] 需要 root 权限，正在使用 sudo 继续..."
  exec sudo bash "$0" "$@"
fi

echo "==> 复制 service 文件到 ${SYSTEMD_DIR}"
cp "${DEPLOY_SRC}" "${SYSTEMD_DIR}/jwfvla-deploy.service"
cp "${DAEMON_SRC}" "${SYSTEMD_DIR}/jwfvla-daemon.service"

echo "==> 重载 systemd 配置"
systemctl daemon-reload

echo "==> 设置开机自启"
systemctl enable jwfvla-deploy.service jwfvla-daemon.service

echo "==> 重启服务"
systemctl restart jwfvla-deploy.service jwfvla-daemon.service

echo "==> 服务状态"
systemctl --no-pager --full status jwfvla-deploy.service | sed -n '1,20p'
systemctl --no-pager --full status jwfvla-daemon.service | sed -n '1,20p'

echo "==> Active 检查"
if [[ "$(systemctl is-active jwfvla-deploy.service)" != "active" ]]; then
  echo "[错误] jwfvla-deploy.service 未处于 active 状态"
  print_recent_logs jwfvla-deploy.service
  exit 3
fi
if [[ "$(systemctl is-active jwfvla-daemon.service)" != "active" ]]; then
  echo "[错误] jwfvla-daemon.service 未处于 active 状态"
  print_recent_logs jwfvla-daemon.service
  exit 4
fi

echo "==> 健康检查: http://127.0.0.1:8000/v1/models"
if command -v curl >/dev/null 2>&1; then
  if curl --noproxy '*' -fsS "http://127.0.0.1:8000/v1/models" >/tmp/jwfvla_models_check.json; then
    echo "[OK] 模型服务可用"
    sed -n '1,5p' /tmp/jwfvla_models_check.json
  else
    echo "[错误] 模型接口检查失败"
    print_recent_logs jwfvla-deploy.service
    exit 2
  fi
else
  echo "[提示] 未找到 curl，跳过接口检查。请手动验证。"
fi

echo "==> 完成"
