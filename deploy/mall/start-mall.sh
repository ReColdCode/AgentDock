#!/usr/bin/env bash
# AgentDock 商城启动（服务器 /mnt/10t/tangxianhui/txh_dev/agentdock/mall 下执行）
# 前置：Nacos 已运行且共享配置已发布（./publish-nacos-configs.sh）
set -euo pipefail
cd "$(dirname "$0")"

JVM="-Xms128m -Xmx256m"
run_jar() {
  nohup java $JVM -jar "$1" > "$2" 2>&1 &
  echo "$1 pid=$!"
}

run_jar user-service.jar  user.log
run_jar cart-service.jar  cart.log
run_jar item-service.jar  item.log
run_jar trade-service.jar trade.log
run_jar pay-service.jar   pay.log
echo "5个业务服务已启动，等待35秒注册与初始化..."
sleep 35
run_jar hm-gateway.jar gateway.log
echo "网关已启动。查看日志: tail -f ~/txh_dev/agentdock/mall/*.log"
