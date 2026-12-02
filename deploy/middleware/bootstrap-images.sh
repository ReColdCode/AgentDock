#!/usr/bin/env bash
# AgentDock 中间件镜像引导：多源容错拉取 + retag + compose 启动
# 用法：在 deploy/middleware/ 目录下执行；输出写入 bootstrap.log
set -o pipefail
cd "$(dirname "$0")"
log(){ echo "[$(date +%H:%M:%S)] $*"; }

pull_with_fallback(){
  local canonical="$1"; shift
  local m
  for m in "$@"; do
    log "PULL $canonical via $m ..."
    if docker pull "$m/$canonical"; then
      docker tag "$m/$canonical" "$canonical"
      log "OK $canonical (via $m)"
      return 0
    fi
    log "FAIL via $m, 尝试下一源"
  done
  log "ERROR: 所有源均失败: $canonical"
  return 1
}

# redis 已由本地镜像 retag 提供；mysql/rabbitmq 已就位
pull_with_fallback "nacos/nacos-server:v2.2.3" \
  docker.nju.edu.cn docker.m.daocloud.io docker.mirrors.ustc.edu.cn || exit 1

pull_with_fallback "seataio/seata-server:1.6.1" \
  docker.nju.edu.cn docker.m.daocloud.io docker.mirrors.ustc.edu.cn || exit 1

log "compose up ..."
docker compose up -d || { log "ERROR: compose up 失败"; exit 1; }
log "ALL_DONE"
