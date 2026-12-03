#!/usr/bin/env bash
# P1 平台库初始化（服务器执行）——密码服务器侧生成，不经会话/终端输出
# 幂等：可重复执行（CREATE IF NOT EXISTS + ALTER USER 重置密码 + .env 行重写）
set -euo pipefail
cd "$(dirname "$0")"
ENVF=../../platform/.env

DBPWD=$(openssl rand -hex 12)
{
  sed "s/SET_ME_IN_ENV/$DBPWD/" 05-platform-store.sql
  echo "ALTER USER 'agentdock_app'@'%' IDENTIFIED BY '$DBPWD';"
} > /tmp/p1-init.sql

docker exec -i agentdock-mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" --default-character-set=utf8mb4' < /tmp/p1-init.sql
rm -f /tmp/p1-init.sql

sed -i '/^DB_URL=/d; /^PLATFORM_DB_URL=/d' "$ENVF"
# 变量名必须等于字段名大写（pydantic-settings 按字段名匹配：db_url ← DB_URL）
echo "DB_URL=mysql+aiomysql://agentdock_app:$DBPWD@192.168.6.97:13306/agentdock" >> "$ENVF"

# 应用账号连通性验证（密码经 -e 环境变量进容器，不落输出）
docker exec -e P="$DBPWD" agentdock-mysql sh -c 'mysql -uagentdock_app -p"$P" -N -e "use agentdock; select 1 as ok"' 2>/dev/null
echo "ENV_LINES=$(grep -c '^DB_URL=' "$ENVF")"
