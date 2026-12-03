#!/usr/bin/env bash
# LiteLLM 引导：ghcr.io 镜像由本地中转载入（镜像已在本地 docker load 或导入）
# 本脚本仅负责启动栈并做健康检查
set -euo pipefail
cd "$(dirname "$0")"
log(){ echo "[$(date +%H:%M:%S)] $*"; }

docker compose up -d || { log "ERROR: compose up 失败"; exit 1; }

for i in $(seq 1 30); do
  code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 4 http://127.0.0.1:14000/health/liveliness || true)
  if [ "$code" = "200" ]; then log "ALL_DONE litellm healthy"; exit 0; fi
  sleep 4
done
log "ERROR: 120秒内未就绪"; docker compose logs --tail 30 litellm; exit 1
