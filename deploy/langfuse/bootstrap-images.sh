#!/usr/bin/env bash
# Langfuse 镜像引导：docker.io 系走显式加速源；langfuse 自家 registry 直连
set -o pipefail
cd "$(dirname "$0")"
log(){ echo "[$(date +%H:%M:%S)] $*"; }

pull_mirror(){ # pull_mirror <完整canonical> <加速源路径>
  local canonical="$1" via="$2"
  log "PULL $via"
  if docker pull "$via"; then docker tag "$via" "$canonical"; log "OK $canonical"; return 0; fi
  log "FAIL $via"; return 1
}

# docker.io 系：依次尝试 daocloud / 1ms.run
for pair in "clickhouse/clickhouse-server:26.3.62.3|docker.m.daocloud.io/clickhouse/clickhouse-server:26.3.62.3" \
            "minio/minio:latest|docker.m.daocloud.io/minio/minio:latest" \
            "redis:7|docker.m.daocloud.io/library/redis:7" \
            "postgres:17|docker.m.daocloud.io/library/postgres:17"; do
  canonical="${pair%%|*}"; via="${pair##*|}"
  pull_mirror "$canonical" "$via" || pull_mirror "$canonical" "${via/docker.m.daocloud.io/docker.1ms.run}" || { log "ERROR: $canonical"; exit 1; }
done

# langfuse 自家 registry 直连（Cloudflare 前置，一般可达）
docker pull docker.langfuse.com/langfuse/langfuse:4      || { log "ERROR: langfuse-web 镜像"; exit 1; }
docker pull docker.langfuse.com/langfuse/langfuse-worker:4 || { log "ERROR: langfuse-worker 镜像"; exit 1; }
log "langfuse 镜像 OK"

docker compose up -d || { log "ERROR: compose up"; exit 1; }
log "ALL_DONE"
