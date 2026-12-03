#!/usr/bin/env bash
# AgentDock platform 启动（服务器 ~/txh_dev/agentdock/platform 下执行）
# 前置：.venv 已创建并安装依赖；.env 已就位
set -euo pipefail
cd "$(dirname "$0")/../platform"

# 停旧进程（方括号防自匹配；本脚本单独执行，无其他 jar 字样）
pkill -f "uvicorn app.main:ap[p]" 2>/dev/null || true
sleep 1

nohup .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 15000 > platform.log 2>&1 &
echo "platform pid=$!"
echo "日志: tail -f ~/txh_dev/agentdock/platform/platform.log"
