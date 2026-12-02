#!/usr/bin/env bash
# AgentDock 商城停止（按 jar 名精确匹配，[x] 防止匹配到本脚本自身）
set -uo pipefail
for j in user-service cart-service item-service trade-service pay-service hm-gateway; do
  pkill -f "${j}.ja[r]" && echo "stopped $j" || echo "$j 未在运行"
done
