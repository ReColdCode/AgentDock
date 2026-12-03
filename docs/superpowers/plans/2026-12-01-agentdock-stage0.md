# AgentDock 阶段 0（最小闭环）实施计划

> **执行进度**：**阶段 0 全部完成（2026-12-03）**——Task 1~7 验收通过，证据见 docs/notes/05-阶段0验收与基线.md。

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 商城微服务在服务器跑通，裸 Agent（FastAPI + LangGraph）通过 1 个查商品工具调商城真实数据，Langfuse 自托管可见全链路 trace——浏览器问→Agent 查商品→流式回答。

**Architecture:** 中间件（MySQL/Redis/RabbitMQ/Nacos/Seata）以受限容器跑在实验室服务器 `~/txh_dev/agentdock/`；6 个 Java 微服务以 jar 跑在服务器；Agent 服务阶段 0 跑在本地 Windows（阶段 1 才上服务器）；LLM 直连 DeepSeek（阶段 1 才引入 LiteLLM）。

**Tech Stack:** Java 11 / Spring Boot 2.7.12 / Spring Cloud Alibaba（既有，零包名改动）；Python 3.12 / FastAPI / langchain 1.x / httpx / langfuse SDK；Docker Compose。

**Spec:** `docs/superpowers/specs/2026-12-01-agentdock-design.md`（第 8 节阶段 0、第 9 节部署约定、第 5.1 节不改包名原则）。

## Global Constraints

- 服务器（192.168.6.97）一切写操作仅限 `~/txh_dev/agentdock/` 内；**绝不触碰/改动/清理他人容器、卷、端口**；所有服务器命令经 `python C:\Users\97653\.ssh\sshx.py '<命令>'`（PowerShell 单引号包裹，命令内避免 `$` 转义问题）。
- 端口分配（2026-12-02 按实际配置核实修正）：MySQL **13306**、Redis **6380**、RabbitMQ **5672**/**15672**、Nacos **8848**/**9848**、Seata **8091**/**7091**、Langfuse Web **13000**、hm-gateway **15280**（原 8080 被占）；服务实际端口与占用核实结论：user **8084**、cart **8082**、item **8081**（计划初稿误记为 8083，实际 8081 空闲，无需改）、trade **8085**、pay **8086**。
- 容器命名 `agentdock-*`，compose 项目名 `agentdock-*`，每个容器设 mem_limit。
- 不改 Java 包名/不重组目录/不删 hm-service；MySQL root 密码 `<MYSQL_PASSWORD>`（测试数据，无敏感性）；RabbitMQ `hmall/123`、vhost `/hmall`。
- 密钥不入 git：`platform/.env` 已被根 `.gitignore` 的 `.env` 规则覆盖，提交前用 `git status` 复核。
- 提交信息末尾加 `Co-Authored-By: Claude Code <noreply@anthropic.com>`。
- Python 统一 venv：`platform/.venv`；测试框架 pytest。

---

### Task 1: 本地构建环境 + 商城可执行化改造

**Files:**
- Create: `D:\tools\` 下的 Maven（便携版，实际取 3.9.16）
- Modify: `user-service/pom.xml`（补 nacos-config/bootstrap 依赖 + spring-boot-maven-plugin + finalName）、`trade-service/pom.xml`、`pay-service/pom.xml`（补插件；cart 已有无需改）
- Modify: `hm-gateway/src/main/resources/application.yaml:2`（端口 8080→15280）
- Modify: `user-service/src/main/resources/application.yaml`（移除硬编码 datasource 与 nacos 地址）+ Create `user-service/src/main/resources/bootstrap.yaml`（user 原本没有 bootstrap，是不走配置中心的异类，本次对齐）
- Modify: 5 个既有 `src/main/resources/bootstrap.yaml`（cart/item/trade/pay/gateway 的 Nacos 地址）；item-service 实际端口 8081 空闲，无需改动

**Interfaces:**
- Produces: 6 个可执行 jar（最终文件名固定为 `hm-gateway.jar`、`user-service.jar`、`cart-service.jar`、`item-service.jar`、`trade-service.jar`、`pay-service.jar`，Task 3 部署依赖此命名）；网关端口 15280、item 端口 8081（Task 4 的 `item_service_url` 与 Task 3 验证依赖）。

- [x] **Step 1: 安装便携版 Maven（清华镜像）+ 阿里云仓库加速**

实际执行：镜像上 3.9.9 已下架，取 **3.9.16**（`D:\tools\apache-maven-3.9.16`）；`conf/settings.xml` 写入 aliyun central 镜像。JAVA_HOME 已是 `D:\development\JDK11`。

- [x] **Step 2: 端口处理（按实际核实修正）**

仅网关 `hm-gateway/application.yaml` 8080→**15280**（8080 被共享服务器占用）；item-service 实际配置即为 8081（空闲），无需改。

- [x] **Step 3: bootstrap.yaml 切换 Nacos 地址（含 user 特例）**

cart/item/trade/pay/gateway 五个既有 `bootstrap.yaml` 的 `server-addr: 192.168.58.128:8848` → `192.168.6.97:8848`；user-service 原本没有 bootstrap.yaml（datasource 硬编码旧虚拟机地址），新建 bootstrap.yaml（shared-jdbc/log/swagger）+ pom 补 nacos-config、bootstrap 依赖 + application.yaml 删硬编码块、加 `hm.db.database: hm-user`——与其他服务对齐。

- [x] **Step 4: pom 补 spring-boot-maven-plugin 与 finalName（按实际修正）**

`user-service/pom.xml`、`trade-service/pom.xml`、`pay-service/pom.xml` 在 `</dependencies>` 之后追加（**cart 实际已有，无需改**；hm-gateway 与 item-service 已有）：

```xml
    <build>
        <finalName>${project.artifactId}</finalName>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
```

- [x] **Step 5: 构建验证**

```powershell
D:\tools\apache-maven-3.9.9\bin\mvn.cmd -pl hm-gateway,user-service,cart-service,item-service,trade-service,pay-service -am -DskipTests package
```

预期：BUILD SUCCESS，六个模块 target/ 下各生成上表命名 jar。若失败，依据报错修复（常见：lombok 与 JDK11 兼容已由父 pom 固定，无需处理）。

- [x] **Step 6: 提交**

```powershell
git add -A; git commit -m "build: 商城可执行化——端口避让(15280/item8081保持)、Nacos切至新服务器、补spring-boot插件

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: 中间件容器编排与 MySQL 初始化

**Files:**
- Create: `deploy/middleware/docker-compose.yml`
- Create: `deploy/middleware/mysql-init/01-schema.sql`
- Create: `deploy/middleware/mysql-init/02-seed.sql`

**Interfaces:**
- Produces: 服务器 `~/txh_dev/agentdock/middleware/` 下运行的 5 个容器；`hm-item` 库含 `item` 表与种子数据（Task 3 冒烟、Task 4 工具数据源依赖）；MySQL root 密码 `<MYSQL_PASSWORD>`（Task 3 的 shared-jdbc 配置依赖）。

- [x] **Step 1: 编写 docker-compose.yml**

```yaml
name: agentdock-mw
services:
  mysql:
    image: mysql:8.0
    container_name: agentdock-mysql
    restart: unless-stopped
    mem_limit: 2g
    environment:
      MYSQL_ROOT_PASSWORD: <MYSQL_PASSWORD>
      TZ: Asia/Shanghai
    command: --character-set-server=utf8mb4 --collation-server=utf8mb4_general_ci
    ports: ["13306:3306"]
    volumes:
      - agentdock-mysql-data:/var/lib/mysql
      - ./mysql-init:/docker-entrypoint-initdb.d:ro
  redis:
    image: redis:7.2
    container_name: agentdock-redis
    restart: unless-stopped
    mem_limit: 512m
    ports: ["6380:6379"]
    volumes: [agentdock-redis-data:/data]
  rabbitmq:
    image: rabbitmq:3.12-management
    container_name: agentdock-rabbitmq
    restart: unless-stopped
    mem_limit: 1g
    environment:
      RABBITMQ_DEFAULT_USER: hmall
      RABBITMQ_DEFAULT_PASS: "123"
      RABBITMQ_DEFAULT_VHOST: /hmall
    ports: ["5672:5672", "15672:15672"]
    volumes: [agentdock-rabbit-data:/var/lib/rabbitmq]
  nacos:
    image: nacos/nacos-server:v2.2.3
    container_name: agentdock-nacos
    restart: unless-stopped
    mem_limit: 1g
    environment:
      MODE: standalone
      JVM_XMS: 256m
      JVM_XMX: 512m
      TZ: Asia/Shanghai
    ports: ["8848:8848", "9848:9848"]
    volumes: [agentdock-nacos-logs:/home/nacos/logs]
  seata:
    image: seataio/seata-server:1.6.1
    container_name: agentdock-seata
    restart: unless-stopped
    mem_limit: 1g
    environment:
      SEATA_IP: 192.168.6.97
      SEATA_PORT: "8091"
      STORE_MODE: file
      TZ: Asia/Shanghai
    ports: ["8091:8091", "7091:7091"]
volumes:
  agentdock-mysql-data: {}
  agentdock-redis-data: {}
  agentdock-rabbit-data: {}
  agentdock-nacos-logs: {}
```

- [x] **Step 2: 编写 01-schema.sql（5 库 + item 表 + 各库 undo_log）**

```sql
CREATE DATABASE IF NOT EXISTS `hm-item`  DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS `hm-user`  DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS `hm-cart`  DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS `hm-trade` DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS `hm-pay`   DEFAULT CHARACTER SET utf8mb4;

USE `hm-item`;
CREATE TABLE `item` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '商品id',
  `name` VARCHAR(256) NOT NULL COMMENT 'SKU名称',
  `price` INT NOT NULL COMMENT '价格（分）',
  `stock` INT NOT NULL DEFAULT 0 COMMENT '库存数量',
  `image` VARCHAR(512) DEFAULT '' COMMENT '商品图片',
  `category` VARCHAR(64) DEFAULT '' COMMENT '类目',
  `brand` VARCHAR(64) DEFAULT '' COMMENT '品牌',
  `spec` VARCHAR(512) DEFAULT '' COMMENT '规格',
  `sold` INT NOT NULL DEFAULT 0 COMMENT '销量',
  `comment_count` INT NOT NULL DEFAULT 0 COMMENT '评论数',
  `isAD` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否广告',
  `status` INT NOT NULL DEFAULT 1 COMMENT '1正常2下架3删除',
  `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `creater` BIGINT DEFAULT NULL,
  `updater` BIGINT DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_update_time` (`update_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品表';

-- Seata AT 模式每业务库需要 undo_log（五库逐一建，结构相同）
```

其后追加 5 段（仅 USE 行不同）：

```sql
USE `hm-item`;
CREATE TABLE `undo_log` (
  `branch_id` BIGINT NOT NULL, `xid` VARCHAR(128) NOT NULL, `context` VARCHAR(128) NOT NULL,
  `rollback_info` LONGBLOB NOT NULL, `log_status` INT NOT NULL,
  `log_created` DATETIME(6) NOT NULL, `log_modified` DATETIME(6) NOT NULL,
  UNIQUE KEY `ux_undo_log` (`xid`, `branch_id`)
) ENGINE=InnoDB COMMENT='seata AT undo_log';

USE `hm-user`;
CREATE TABLE `undo_log` (
  `branch_id` BIGINT NOT NULL, `xid` VARCHAR(128) NOT NULL, `context` VARCHAR(128) NOT NULL,
  `rollback_info` LONGBLOB NOT NULL, `log_status` INT NOT NULL,
  `log_created` DATETIME(6) NOT NULL, `log_modified` DATETIME(6) NOT NULL,
  UNIQUE KEY `ux_undo_log` (`xid`, `branch_id`)
) ENGINE=InnoDB COMMENT='seata AT undo_log';

USE `hm-cart`;
CREATE TABLE `undo_log` (
  `branch_id` BIGINT NOT NULL, `xid` VARCHAR(128) NOT NULL, `context` VARCHAR(128) NOT NULL,
  `rollback_info` LONGBLOB NOT NULL, `log_status` INT NOT NULL,
  `log_created` DATETIME(6) NOT NULL, `log_modified` DATETIME(6) NOT NULL,
  UNIQUE KEY `ux_undo_log` (`xid`, `branch_id`)
) ENGINE=InnoDB COMMENT='seata AT undo_log';

USE `hm-trade`;
CREATE TABLE `undo_log` (
  `branch_id` BIGINT NOT NULL, `xid` VARCHAR(128) NOT NULL, `context` VARCHAR(128) NOT NULL,
  `rollback_info` LONGBLOB NOT NULL, `log_status` INT NOT NULL,
  `log_created` DATETIME(6) NOT NULL, `log_modified` DATETIME(6) NOT NULL,
  UNIQUE KEY `ux_undo_log` (`xid`, `branch_id`)
) ENGINE=InnoDB COMMENT='seata AT undo_log';

USE `hm-pay`;
CREATE TABLE `undo_log` (
  `branch_id` BIGINT NOT NULL, `xid` VARCHAR(128) NOT NULL, `context` VARCHAR(128) NOT NULL,
  `rollback_info` LONGBLOB NOT NULL, `log_status` INT NOT NULL,
  `log_created` DATETIME(6) NOT NULL, `log_modified` DATETIME(6) NOT NULL,
  UNIQUE KEY `ux_undo_log` (`xid`, `branch_id`)
) ENGINE=InnoDB COMMENT='seata AT undo_log';
```

（阶段 0 仅 item 表必需；user/address/cart/order 等表推迟到阶段 1 下单链路时按需补建。）

- [x] **Step 3: 编写 02-seed.sql（12 条数码商品种子数据）**

```sql
USE `hm-item`;
INSERT INTO `item` (`name`,`price`,`stock`,`category`,`brand`,`spec`,`sold`,`comment_count`,`status`) VALUES
('小米 Redmi Buds6 悦耳版 蓝牙耳机', 19900, 500, '耳机', '小米', '白色 入耳式', 1200, 320, 1),
('华为 FreeBuds SE 2 蓝牙耳机',     15900, 300, '耳机', '华为', '冰霜银 半入耳', 980, 210, 1),
('漫步者 Lolli3 ANC 蓝牙耳机',      29900, 200, '耳机', '漫步者', '黑色 主动降噪', 650, 180, 1),
('一加 Buds V 蓝牙耳机',            24900, 150, '耳机', '一加', '紫色 入耳式', 430, 96, 1),
('小米 14 Ultra 手机',             649900,  80, '手机', '小米', '16G+512G 黑', 210, 88, 1),
('荣耀 100 Pro 手机',              369900, 120, '手机', '荣耀', '16G+256G 蓝', 190, 66, 1),
('联想 拯救者 R9000P 笔记本',      829900,  40, '笔记本', '联想', 'R9 32G 1T', 150, 52, 1),
('华为 MateBook 14 笔记本',        599900,  60, '笔记本', '华为', 'i5 16G 512G', 170, 47, 1),
('罗技 MX Keys S 键盘',             79900, 220, '键盘', '罗技', '无线 石墨黑', 540, 130, 1),
('达尔优 A98 Pro 键盘',             39900, 350, '键盘', '达尔优', '三模 岩灰', 380, 91, 1),
('罗技 MX Master 3S 鼠标',          69900, 260, '鼠标', '罗技', '无线 石墨黑', 610, 155, 1),
('小米 20000mAh 充电宝 50W',        19900, 800, '充电宝', '小米', '黑白双色', 2300, 470, 1);
```

- [x] **Step 4: 推送并启动（服务器目录内）**

```powershell
python C:\Users\97653\.ssh\sshx.py 'mkdir -p ~/txh_dev/agentdock/middleware/mysql-init'
python C:\Users\97653\.ssh\sshx.py --put deploy/middleware/docker-compose.yml ~/txh_dev/agentdock/middleware/docker-compose.yml
python C:\Users\97653\.ssh\sshx.py --put deploy/middleware/mysql-init/01-schema.sql ~/txh_dev/agentdock/middleware/mysql-init/01-schema.sql
python C:\Users\97653\.ssh\sshx.py --put deploy/middleware/mysql-init/02-seed.sql ~/txh_dev/agentdock/middleware/mysql-init/02-seed.sql
python C:\Users\97653\.ssh\sshx.py 'cd ~/txh_dev/agentdock/middleware && docker compose up -d 2>&1 | tail -8'
```

预期：5 个容器创建。镜像拉取走服务器已配置的镜像加速。MySQL 首次初始化会自动执行 init 脚本（约 30~60 秒）。

- [x] **Step 5: 验证**

```powershell
python C:\Users\97653\.ssh\sshx.py 'docker ps --filter name=agentdock --format "{{.Names}}: {{.Status}}"'
python C:\Users\97653\.ssh\sshx.py 'sleep 30; docker exec agentdock-mysql mysql -uroot -p<MYSQL_PASSWORD> -e "SELECT COUNT(*) AS items FROM `hm-item`.item" 2>/dev/null; curl -s -o /dev/null -w "nacos:%{http_code}\n" http://127.0.0.1:8848/nacos/'
```

预期：5 容器 Up；items=12；nacos:200。（注意 PowerShell 下命令内反引号需照原样传递，若转义报错把 SQL 查询改为 `SELECT COUNT(*) FROM hm-item.item` 去掉反引号。）

- [x] **Step 6: 提交**

```powershell
git add deploy/; git commit -m "deploy: 中间件编排(MySQL/Redis/MQ/Nacos/Seata)与hm-item初始化数据

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: Nacos 共享配置发布 + 商城部署启动

**Files:**
- Create: `deploy/mall/publish-nacos-configs.sh`（在服务器执行）
- Create: `deploy/mall/start-mall.sh`（在服务器执行）

**Interfaces:**
- Consumes: Task 1 的 6 个 jar 与端口（15280/item8081保持）、Task 2 的中间件端口与密码。
- Produces: 服务器上运行的全部商城服务；`http://192.168.6.97:8081/items/1`（Task 4 工具依赖）与 `http://192.168.6.97:15280/items/1`（网关冒烟）。

- [x] **Step 1: 编写并推送 Nacos 配置发布脚本**

`deploy/mall/publish-nacos-configs.sh`：

```bash
#!/usr/bin/env bash
# 发布 hmall 微服务依赖的 5 个 Nacos 共享配置
set -e
NACOS=http://192.168.6.97:8848
pub() { curl -s -X POST "$NACOS/nacos/v1/cs/configs" \
  --data-urlencode "dataId=$1" --data-urlencode "group=DEFAULT_GROUP" \
  --data-urlencode "content=$2"; echo " <- $1"; }

pub shared-jdbc.yaml 'spring:
  datasource:
    driver-class-name: com.mysql.cj.jdbc.Driver
    url: jdbc:mysql://192.168.6.97:13306/${hm.db.database}?useUnicode=true&characterEncoding=UTF-8&serverTimezone=Asia/Shanghai&useSSL=false&allowPublicKeyRetrieval=true
    username: root
    password: <MYSQL_PASSWORD>
    hikari:
      maximum-pool-size: 10
      minimum-idle: 2'

pub shared-mq.yaml 'spring:
  rabbitmq:
    host: 192.168.6.97
    port: 5672
    virtual-host: /hmall
    username: hmall
    password: "123"'

pub shared-seata.yaml 'seata:
  enabled: true
  application-id: ${spring.application.name}
  tx-service-group: hmall
  service:
    vgroup-mapping:
      hmall: default
    grouplist:
      default: 192.168.6.97:8091
  registry:
    type: file
  config:
    type: file'

pub shared-log.yaml 'logging:
  level:
    com.hmall: info'

pub shared-swagger.yaml 'hm:
  swagger:
    enabled: false'
```

- [x] **Step 2: 编写并推送启动脚本**

`deploy/mall/start-mall.sh`（自动探测宿主机 java，无则逐个用 docker 跑）：

```bash
#!/usr/bin/env bash
# AgentDock 商城启动（服务器 ~/txh_dev/agentdock/mall 下执行）
cd "$(dirname "$0")"
JVM="-Xms128m -Xmx256m"
run_jar() { nohup java $JVM -jar "$1" > "$2" 2>&1 & echo "$1 pid=$!"; }
if command -v java >/dev/null 2>&1; then
  run_jar user-service.jar  user.log
  run_jar cart-service.jar  cart.log
  run_jar item-service.jar  item.log
  run_jar trade-service.jar trade.log
  run_jar pay-service.jar   pay.log
  sleep 25
  run_jar hm-gateway.jar    gateway.log
else
  drun() { docker run -d --name agentdock-$1 --memory 384m --network host \
    -v "$PWD/$2":/app/app.jar openjdk:11-jre-slim java -Xmx256m -jar /app/app.jar; }
  drun user  user-service.jar
  drun cart  cart-service.jar
  drun item  item-service.jar
  drun trade trade-service.jar
  drun pay   pay-service.jar
  sleep 40
  drun gateway hm-gateway.jar
fi
```

（docker 分支用 `--network host` 直用宿主端口，避免端口映射冲突；仅当宿主无 java 时使用。）

- [x] **Step 3: 推送 jar 与脚本，发布配置**

```powershell
python C:\Users\97653\.ssh\sshx.py 'mkdir -p ~/txh_dev/agentdock/mall'
python C:\Users\97653\.ssh\sshx.py --put deploy/mall/publish-nacos-configs.sh ~/txh_dev/agentdock/mall/
python C:\Users\97653\.ssh\sshx.py --put deploy/mall/start-mall.sh ~/txh_dev/agentdock/mall/
python C:\Users\97653\.ssh\sshx.py --put hm-gateway/target/hm-gateway.jar ~/txh_dev/agentdock/mall/
python C:\Users\97653\.ssh\sshx.py --put user-service/target/user-service.jar ~/txh_dev/agentdock/mall/
python C:\Users\97653\.ssh\sshx.py --put cart-service/target/cart-service.jar ~/txh_dev/agentdock/mall/
python C:\Users\97653\.ssh\sshx.py --put item-service/target/item-service.jar ~/txh_dev/agentdock/mall/
python C:\Users\97653\.ssh\sshx.py --put trade-service/target/trade-service.jar ~/txh_dev/agentdock/mall/
python C:\Users\97653\.ssh\sshx.py --put pay-service/target/pay-service.jar ~/txh_dev/agentdock/mall/
python C:\Users\97653\.ssh\sshx.py 'cd ~/txh_dev/agentdock/mall && chmod +x publish-nacos-configs.sh start-mall.sh && ./publish-nacos-configs.sh'
```

预期：5 行发布结果均为 `true`。

- [x] **Step 4: 启动并验证注册与接口**

```powershell
python C:\Users\97653\.ssh\sshx.py 'cd ~/txh_dev/agentdock/mall && ./start-mall.sh'
python C:\Users\97653\.ssh\sshx.py 'sleep 40; for s in user-service cart-service item-service trade-service pay-service gateway; do curl -s "http://127.0.0.1:8848/nacos/v1/ns/instance/list?serviceName=$s" | grep -o "\"healthy\":true" | head -1 | xargs echo "$s:"; done'
python C:\Users\97653\.ssh\sshx.py 'curl -s http://127.0.0.1:8081/items/1 | head -c 200; echo; curl -s http://127.0.0.1:15280/items/1 | head -c 200'
```

预期：服务名查询返回 `healthy:true`（≥5 个即可接受，个别未注册时查对应 `~/txh_dev/agentdock/mall/*.log` 排错）；两条商品 JSON 含"小米 Redmi Buds6"。注意：Nacos 服务名里网关注册名是 `gateway`（其 `spring.application.name` 为 gateway）。

- [x] **Step 5: 提交**

```powershell
git add deploy/; git commit -m "deploy: Nacos共享配置发布与商城启动脚本

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: platform 骨架与商品查询工具（TDD）

**Files:**
- Create: `platform/requirements.txt`、`platform/app/__init__.py`、`platform/app/config.py`、`platform/app/tools/__init__.py`、`platform/app/tools/items.py`
- Test: `platform/tests/__init__.py`、`platform/tests/test_search_items.py`

**Interfaces:**
- Produces: `app.config.settings`（字段见代码，Task 5 依赖 `deepseek_api_key/model_name/langfuse_*`）；工具 `search_items`（Task 5 装配进 Agent）。

- [x] **Step 1: 建 venv 与依赖**

```powershell
cd D:\projectsCode\hmall\platform
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install fastapi "uvicorn[standard]" "langchain>=1.0,<2.0" "openai>=1.50" httpx pydantic pydantic-settings python-dotenv "langfuse>=3.0" pytest pytest-asyncio respx
pip freeze > requirements.txt
```

- [x] **Step 2: 写失败测试**

`platform/tests/test_search_items.py`：

```python
import json
import respx
import pytest
from app.config import settings

PAGE = {"total": 2, "pages": 1, "list": [
    {"id": 1, "name": "小米 Redmi Buds6 蓝牙耳机", "price": 19900, "stock": 500,
     "brand": "小米", "category": "耳机", "spec": "白色", "sold": 10, "status": 1},
    {"id": 2, "name": "联想 拯救者 R9000P 笔记本", "price": 829900, "stock": 40,
     "brand": "联想", "category": "笔记本", "spec": "R9", "sold": 3, "status": 1},
]}

@pytest.mark.asyncio
@respx.mock
async def test_keyword_filter_and_mapping():
    from app.tools.items import search_items
    respx.get(f"{settings.item_service_url}/items/page").respond(200, json=PAGE)
    out = await search_items.ainvoke({"keyword": "蓝牙耳机"})
    data = json.loads(out)
    assert len(data) == 1
    assert data[0]["name"] == "小米 Redmi Buds6 蓝牙耳机"
    assert data[0]["price"] == 19900

@pytest.mark.asyncio
@respx.mock
async def test_empty_keyword_returns_all():
    from app.tools.items import search_items
    respx.get(f"{settings.item_service_url}/items/page").respond(200, json=PAGE)
    data = json.loads(await search_items.ainvoke({"keyword": ""}))
    assert len(data) == 2
```

- [x] **Step 3: 跑测试确认失败**

```powershell
python -m pytest tests/test_search_items.py -v
```

预期：FAIL（ModuleNotFoundError: app）。

- [x] **Step 4: 最小实现**

`platform/app/config.py`：

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    model_name: str = "deepseek-chat"
    item_service_url: str = "http://192.168.6.97:8081"
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "http://192.168.6.97:13000"

settings = Settings()
```

`platform/app/tools/items.py`：

```python
import json
import httpx
from langchain.tools import tool
from app.config import settings

@tool
async def search_items(keyword: str, max_results: int = 5) -> str:
    """在商城中搜索商品。keyword 为中文关键词（空串表示浏览在售商品）；
    返回匹配商品的 JSON 列表，字段含 id、name、price（单位：分）、stock、brand、category。"""
    params = {"pageNo": 1, "pageSize": 20}
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(f"{settings.item_service_url}/items/page", params=params)
        resp.raise_for_status()
        rows = (resp.json() or {}).get("list") or []
    kw = (keyword or "").strip().lower()
    hits = [x for x in rows
            if not kw or kw in f"{x.get('name', '')}{x.get('brand', '')}{x.get('category', '')}".lower()]
    hits = hits[: max(1, min(max_results, 10))]
    return json.dumps(
        [{"id": x.get("id"), "name": x.get("name"), "price": x.get("price"),
          "stock": x.get("stock"), "brand": x.get("brand"), "category": x.get("category")}
         for x in hits], ensure_ascii=False)
```

- [x] **Step 5: 跑测试通过 + 联网冒烟**

```powershell
python -m pytest tests/test_search_items.py -v
python -c "import asyncio; from app.tools.items import search_items; print(asyncio.run(search_items.ainvoke({'keyword': '蓝牙耳机'})))"
```

预期：2 PASS；冒烟输出 4 条耳机商品 JSON（真实调服务器 item-service）。

- [x] **Step 6: 提交**

```powershell
git add platform/; git commit -m "feat(platform): 商品搜索工具 search_items（TDD）

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: Agent 图、SSE 接口与演示页

**Files:**
- Create: `platform/app/agent/__init__.py`、`platform/app/agent/graph.py`、`platform/app/obs/__init__.py`、`platform/app/obs/langfuse.py`、`platform/app/api/__init__.py`、`platform/app/api/chat.py`、`platform/app/main.py`、`platform/static/index.html`、`platform/.env.example`
- Test: `platform/tests/test_chat_api.py`

**Interfaces:**
- Consumes: Task 4 的 `search_items`、`settings`。
- Produces: `POST /api/chat`（SSE，事件 `{"delta": "..."}` / `{"tool": "search_items", "args": {...}}` / `{"done": true}`）；`GET /` 演示页；`build_agent()` 工厂。

- [x] **Step 1: 写失败测试（SSE 端点，假 Agent 流）**

`platform/tests/test_chat_api.py`：

```python
from fastapi.testclient import TestClient

class _Chunk:
    def __init__(self, content): self.content = content

class FakeAgent:
    async def astream_events(self, inputs, config=None, version="v2"):
        yield {"event": "on_tool_start", "name": "search_items", "data": {"input": {"keyword": "耳机"}}}
        yield {"event": "on_chat_model_stream", "data": {"chunk": _Chunk("为您找到")}}
        yield {"event": "on_chat_model_stream", "data": {"chunk": _Chunk("4款耳机")}}

def test_chat_sse_stream(monkeypatch):
    from app.main import app
    from app.api import chat as chatmod
    monkeypatch.setattr(chatmod, "build_agent", lambda: FakeAgent())
    monkeypatch.setattr(chatmod, "get_callbacks", lambda: None)
    client = TestClient(app)
    with client.stream("POST", "/api/chat", json={"message": "有哪些耳机"}) as resp:
        assert resp.status_code == 200
        body = "".join(line.decode() for line in resp.iter_raw())
    assert '"tool": "search_items"' in body
    assert "为您找到" in body and "4款耳机" in body
    assert '"done": true' in body
```

- [x] **Step 2: 跑测试确认失败**

```powershell
python -m pytest tests/test_chat_api.py -v
```

预期：FAIL（ModuleNotFoundError: app.main）。

- [x] **Step 3: 实现**

`platform/app/agent/graph.py`：

```python
from functools import lru_cache
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from app.config import settings
from app.tools.items import search_items

SYSTEM_PROMPT = (
    "你是商城的 AI 导购助手，用简洁中文回答。"
    "凡涉及商品、价格、库存的信息，必须先调用搜索工具获取真实数据，严禁编造。"
    "工具返回的价格单位是分，向用户展示时换算为元。"
)

@lru_cache
def build_agent():
    model = init_chat_model(
        settings.model_name,
        model_provider="openai",
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        temperature=0.2,
    )
    return create_agent(model, tools=[search_items], system_prompt=SYSTEM_PROMPT)
```

`platform/app/obs/langfuse.py`：

```python
from functools import lru_cache
from app.config import settings

@lru_cache
def get_callbacks():
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return None
    from langfuse.langchain import CallbackHandler
    return [CallbackHandler(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )]
```

`platform/app/api/chat.py`：

```python
import json
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.agent.graph import build_agent
from app.obs.langfuse import get_callbacks

router = APIRouter()

class ChatIn(BaseModel):
    message: str

async def _sse(message: str):
    agent = build_agent()
    config = {"callbacks": get_callbacks() or []}
    async for ev in agent.astream_events(
            {"messages": [("user", message)]}, config=config, version="v2"):
        if ev["event"] == "on_chat_model_stream":
            content = getattr(ev["data"].get("chunk"), "content", None)
            if content:
                yield f"data: {json.dumps({'delta': content}, ensure_ascii=False)}\n\n"
        elif ev["event"] == "on_tool_start":
            payload = {"tool": ev["name"], "args": ev["data"].get("input")}
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
    yield 'data: {"done": true}\n\n'

@router.post("/api/chat")
async def chat(body: ChatIn):
    return StreamingResponse(_sse(body.message), media_type="text/event-stream")
```

`platform/app/main.py`：

```python
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.api.chat import router as chat_router

app = FastAPI(title="AgentDock Platform (stage0)")
app.include_router(chat_router)
app.mount("/static", StaticFiles(directory=Path(__file__).parent.parent / "static"), name="static")

@app.get("/")
def index():
    return FileResponse(Path(__file__).parent.parent / "static" / "index.html")
```

`platform/static/index.html`：

```html
<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8"><title>AgentDock 导购助手</title>
<style>
 body{font-family:system-ui;max-width:720px;margin:40px auto;background:#0f1115;color:#e6e6e6}
 #log{border:1px solid #333;border-radius:8px;padding:16px;min-height:300px;white-space:pre-wrap}
 .tool{color:#7ab7ff;font-size:13px}
 form{display:flex;gap:8px;margin-top:12px}
 input{flex:1;padding:10px;border-radius:6px;border:1px solid #444;background:#1a1d24;color:#fff}
 button{padding:10px 20px;border:0;border-radius:6px;background:#4f7cff;color:#fff;cursor:pointer}
</style>
</head>
<body>
<h3>AgentDock 导购助手（阶段0演示）</h3>
<div id="log"></div>
<form onsubmit="return send(event)">
 <input id="msg" placeholder="例如：有哪些蓝牙耳机？300 以内推荐一个" autocomplete="off">
 <button>发送</button>
</form>
<script>
const log = document.getElementById('log');
async function send(e){
 e.preventDefault();
 const msg = document.getElementById('msg').value;
 if(!msg) return false;
 log.textContent += `\n【你】${msg}\n【助手】`;
 const resp = await fetch('/api/chat',{method:'POST',
   headers:{'content-type':'application/json'},body:JSON.stringify({message:msg})});
 const reader = resp.body.getReader();
 const dec = new TextDecoder();
 let buf = '';
 while(true){
   const {done,value} = await reader.read();
   if(done) break;
   buf += dec.decode(value,{stream:true});
   const parts = buf.split('\n\n'); buf = parts.pop();
   for(const p of parts){
     if(!p.startsWith('data:')) continue;
     const ev = JSON.parse(p.slice(5));
     if(ev.delta) log.textContent += ev.delta;
     if(ev.tool) log.textContent += `\n<🔧 调用工具 ${ev.tool}>\n`;
     if(ev.done) log.textContent += '\n\n';
   }
 }
 return false;
}
</script>
</body>
</html>
```

`platform/.env.example`：

```env
DEEPSEEK_API_KEY=sk-xxxx
# LANGFUSE_PUBLIC_KEY=pk-lf-xxx
# LANGFUSE_SECRET_KEY=sk-lf-xxx
```

并复制为 `platform/.env` 填入真实 DeepSeek key（.env 已被 gitignore）。

- [x] **Step 4: 跑测试通过**

```powershell
python -m pytest tests/ -v
```

预期：test_search_items 2 项 + test_chat_api 1 项全 PASS。

- [x] **Step 5: 手工冒烟（真实 LLM）**

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 0.0.0.0 --port 15000
```

另开终端：

```powershell
curl.exe -N -X POST http://localhost:15000/api/chat -H "content-type: application/json" -d "{\"message\":\"有哪些蓝牙耳机\"}"
```

预期：SSE 流式输出，含 `{"tool": "search_items", ...}` 与分块的中文回答（引用种子数据里的耳机与价格，元为单位）。浏览器打开 `http://localhost:15000/` 完整体验。

- [x] **Step 6: 提交**

```powershell
git add platform/; git commit -m "feat(platform): LangGraph导购Agent + SSE流式接口 + 演示页

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6: Langfuse 自托管部署与接入

**Files:**
- Create: `deploy/langfuse/DEPLOY.md`（部署操作记录，含可复现命令）

**Interfaces:**
- Produces: `http://192.168.6.97:13000` 的 Langfuse Web；platform/.env 中的 `LANGFUSE_PUBLIC_KEY/SECRET_KEY` 生效（Task 5 的 `get_callbacks` 自动启用）。

- [x] **Step 1: 在服务器获取官方 compose 并适配**

```powershell
python C:\Users\97653\.ssh\sshx.py 'mkdir -p ~/txh_dev/agentdock/langfuse && cd ~/txh_dev/agentdock/langfuse && (curl -fsSL https://raw.githubusercontent.com/langfuse/langfuse/main/docker-compose.yml -o docker-compose.yml || curl -fsSL https://cdn.jsdelivr.net/gh/langfuse/langfuse/docker-compose.yml -o docker-compose.yml) && sed -i "s/3000:3000/13000:3000/" docker-compose.yml && docker compose -p agentdock-langfuse up -d 2>&1 | tail -6'
```

说明：两个 URL 前者为官方源、后者为国内可达镜像，任一成功即可；仅改 Web 端口映射为 13000，其余（内置 postgres/clickhouse/minio/redis/worker 及开发默认密钥）保持官方原样——**该部署仅限实验环境**。

- [x] **Step 2: 健康验证**

```powershell
python C:\Users\97653\.ssh\sshx.py 'sleep 45; docker compose -f ~/txh_dev/agentdock/langfuse/docker-compose.yml -p agentdock-langfuse ps --format "{{.Name}}: {{.Status}}"; curl -s -o /dev/null -w "langfuse:%{http_code}\n" http://127.0.0.1:13000/api/public/health'
```

预期：全部容器 Up/healthy，`langfuse:200`。

- [x] **Step 3: 初始化组织/项目/密钥（人工步骤）**

浏览器打开 `http://192.168.6.97:13000`：注册管理员账号 → 建组织 `agentdock` → 建项目 `mall` → 在项目 Settings → API Keys 复制 `pk-lf-...` 与 `sk-lf-...`。写入本地 `platform/.env`（替换 .example 中对应两行并去掉注释）。

- [x] **Step 4: 验证 trace 落库**

```powershell
# 重启 uvicorn 后再发一条消息
curl.exe -N -X POST http://localhost:15000/api/chat -H "content-type: application/json" -d "{\"message\":\"推荐一款200元以内的耳机\"}"
```

浏览器刷新 Langfuse → Traces 列表出现新 trace：展开可见 `search_items` 工具调用 span、LLM 调用的 token 用量与耗时。

- [x] **Step 5: 沉淀部署记录并提交**

`deploy/langfuse/DEPLOY.md` 内容包含上述获取/适配/启动/验证命令与"密钥仅存 platform/.env"的提示。提交：

```powershell
git add deploy/langfuse/; git commit -m "deploy: Langfuse自托管部署记录

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7: 阶段 0 验收

**Files:**
- Modify: 本计划文件勾选 checkboxes；`docs/superpowers/specs/2026-12-01-agentdock-design.md` 第 8 节阶段 0 行后标注完成日期。

**Interfaces:**
- Consumes: Task 1~6 全部产出。

- [x] **Step 1: 验收清单逐项执行**

1. `python C:\Users\97653\.ssh\sshx.py 'docker ps --filter name=agentdock --format "{{.Names}}: {{.Status}}"'` → 中间件 5 容器 + Langfuse 栈全 Up；
2. Nacos 控制台（`http://192.168.6.97:8848/nacos`，默认 nacos/nacos）服务列表可见 6 个商城服务实例 healthy；
3. `curl http://192.168.6.97:15280/items/1`（本机直接执行）→ 返回种子商品 JSON；
4. 本机浏览器 `http://localhost:15000/` 提问"300 以内的蓝牙耳机推荐一个"→ 页面显示 🔧 工具调用事件 + 流式回答，价格换算为元且与种子数据一致；
5. Langfuse `http://192.168.6.97:13000` 出现对应 trace（含工具 span 与 token 统计）。

- [x] **Step 2: 资源占用记录（为阶段 2 压测留基线）**

```powershell
python C:\Users\97653\.ssh\sshx.py 'docker stats --no-stream --filter name=agentdock --format "{{.Name}}: {{.MemUsage}}"'
```

把输出记入 `docs/superpowers/specs/2026-12-01-agentdock-design.md` 阶段 0 行后（或本计划 Task 7 下方注释）。

- [x] **Step 3: 提交收尾**

```powershell
git add -A; git commit -m "docs: 阶段0验收通过，记录资源基线

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## 阶段 0 遗留（阶段 1 处理，不在本计划内）

- user/address/cart/order/order_detail/order_logistics/pay_order 建表与种子数据（下单链路需要）；
- LiteLLM 网关上线、接入契约 v1 落地、mall-ops-assistant、Agent 服务上服务器；
- 网关鉴权打通（Agent 以用户 JWT 调网关，而非直连 item-service）。
