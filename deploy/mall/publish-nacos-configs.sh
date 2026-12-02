#!/usr/bin/env bash
# 发布商城微服务依赖的 5 个 Nacos 共享配置
# 密码从 ../middleware/.env 读取（不入 git）
set -euo pipefail
cd "$(dirname "$0")"

# shellcheck disable=SC1091
source ../middleware/.env
NACOS=http://192.168.6.97:8848

pub() { # pub <dataId> <content>
  local r
  r=$(curl -s -X POST "$NACOS/nacos/v1/cs/configs" \
    --data-urlencode "dataId=$1" \
    --data-urlencode "group=DEFAULT_GROUP" \
    --data-urlencode "content=$2" \
    --data-urlencode "username=nacos" \
    --data-urlencode "password=nacos")
  echo "$r <- $1"
  [ "$r" = "true" ] || { echo "发布失败: $1"; exit 1; }
}

# JDBC：注意 \${hm.db.database} 转义——这个占位符要留给 Spring 在服务侧展开
pub shared-jdbc.yaml "spring:
  datasource:
    driver-class-name: com.mysql.cj.jdbc.Driver
    url: jdbc:mysql://192.168.6.97:13306/\${hm.db.database}?useUnicode=true&characterEncoding=UTF-8&serverTimezone=Asia/Shanghai&useSSL=false&allowPublicKeyRetrieval=true
    username: root
    password: ${MYSQL_ROOT_PASSWORD}
    hikari:
      maximum-pool-size: 10
      minimum-idle: 2"

pub shared-mq.yaml "spring:
  rabbitmq:
    host: 192.168.6.97
    port: 5672
    virtual-host: /hmall
    username: hmall
    password: \"123\""

# seata：\${spring.application.name} 同样留给服务侧展开
pub shared-seata.yaml "seata:
  enabled: true
  application-id: \${spring.application.name}
  tx-service-group: hmall
  service:
    vgroup-mapping:
      hmall: default
    grouplist:
      default: 192.168.6.97:8091
  registry:
    type: file
  config:
    type: file"

pub shared-log.yaml "logging:
  level:
    com.hmall: info"

pub shared-swagger.yaml "hm:
  swagger:
    enabled: false"

# 网关动态路由（DynamicRouteLoader 监听此 dataId，发布即热更新，无需重启网关）
# 路径依据各服务 Controller 的 @RequestMapping：/items /carts /users /addresses /orders /pay-orders
pub gateway-routes.json "[
  {\"id\":\"item\",  \"uri\":\"lb://item-service\",  \"predicates\":[{\"name\":\"Path\",\"args\":{\"_genkey_0\":\"/items/**\",\"_genkey_1\":\"/search/**\"}}]},
  {\"id\":\"user\",  \"uri\":\"lb://user-service\",  \"predicates\":[{\"name\":\"Path\",\"args\":{\"_genkey_0\":\"/users/**\",\"_genkey_1\":\"/addresses/**\"}}]},
  {\"id\":\"cart\",  \"uri\":\"lb://cart-service\",  \"predicates\":[{\"name\":\"Path\",\"args\":{\"_genkey_0\":\"/carts/**\"}}]},
  {\"id\":\"trade\", \"uri\":\"lb://trade-service\", \"predicates\":[{\"name\":\"Path\",\"args\":{\"_genkey_0\":\"/orders/**\"}}]},
  {\"id\":\"pay\",   \"uri\":\"lb://pay-service\",   \"predicates\":[{\"name\":\"Path\",\"args\":{\"_genkey_0\":\"/pay-orders/**\"}}]}
]"

echo "全部共享配置发布完成"
