# AgentDock 阶段 1（中台成形）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. 执行模式遵循带教约定（docs/notes/03）：全部代码 AI 写 + 每步讲解；服务器写操作前报备。

**Goal:** 悬浮窗进商城、platform 上服务器、registry 接入契约落地、LiteLLM 上线——"注册即接入"的中台形态首次成型。

**Architecture:** platform 以 venv 直跑服务器（同 Java 服务运维心智）；nginx 增 `/agentdock/` 同源反代（绕开 CORS）；Agent 定义 = `platform/agents/*.yaml` 文件注册包（pen-agent 同思路，版本备份 `.versions/`）；LLM 流量切 LiteLLM 网关。

**Spec:** `docs/superpowers/specs/2026-12-01-agentdock-design.md` 第 2/4 节 + `docs/notes/03/04`。

**视觉基准:** 悬浮窗 `docs/design/widget-mockup.html`（已定稿）；控制台 `console-mockup-v3.html`。

## Global Constraints

- 服务器写操作仅限 `~/txh_dev/agentdock/**`；端口新增：platform **15000**（已核实空闲）、LiteLLM **14000**（待核实）。
- 密钥不入库（.env 系列均 gitignored）；SSH 助手 `python C:\Users\97653\.ssh\sshx.py`，**--put/get 用绝对路径**。
- 长任务 `setsid nohup … > log 2>&1 < /dev/null &`；kill 与后续命令分两次调用（pgrep 自匹配教训）。
- TDD：platform 侧新代码（registry/api）先测后写；tests 全绿才算任务完成。

---

### Task 0: platform 上服务器（venv 直跑）

**Files:**
- Create: `deploy/platform/start-platform.sh`（服务器执行）
- Server: `~/txh_dev/agentdock/platform/`（app/ static/ agents/ requirements.txt .env）

**Steps:**
- [ ] 1. 服务器 Python 检查（`python3 --version`，需 ≥3.10；不足则用 miniconda 方案）
- [ ] 2. 本地打包 platform（tar：app static tests requirements.txt .env.example）→ sftp 上传 → 解压
- [ ] 3. 服务器建 venv：`python3 -m venv .venv && .venv/bin/pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt`（若 3.10 版本解析失败，改按包名安装让 pip 自选兼容版）
- [ ] 4. 上传服务器版 `.env`（与本地同值；item_service_url/langfuse_host 本就是服务器地址，无需改）
- [ ] 5. 写 start-platform.sh（nohup uvicorn 0.0.0.0:15000）→ 启动 → 验证：
  `curl http://127.0.0.1:15000/api/chat`（真实 GLM 对话通）+ 本机浏览器访问 `http://192.168.6.97:15000/`
- [ ] 6. commit + push

### Task 1: 商城悬浮窗真实集成

**Files:**
- Create: `deploy/nginx/html/agentdock/widget.js`、`widget.css`、`avatar.png`（复制自 docs/design）
- Modify: `deploy/nginx/nginx.conf`（加 `location /agentdock/`，含 SSE 必需：`proxy_buffering off; proxy_read_timeout 300s; proxy_http_version 1.1`，`proxy_pass http://192.168.6.97:15000/;` 尾斜杠剥前缀）
- Modify: `hmall-nginx/html/hmall-portal/*.html`（注入 `<link>/<script defer>`，先 index.html，其余页面同法）

**要点:** widget.js 为自包含 IIFE（按原型逻辑：气泡+面板+SSE fetch 解析 delta/tool/done 三事件）；单轮问答（Agent 无会话记忆，阶段1.5 再加）；绿点暂为装饰、阶段2 接 SSE 状态。
**验收:** 浏览器开 `http://192.168.6.97:18081` → 页面右下角出现悬浮助手 → 提问"有哪些键盘" → 工具事件+流式回答；黑框演示页退役删除。

### Task 2: registry + 接入契约 v1

**Files:**
- Create: `platform/agents/mall-user.yaml`（注册包：name/model/temperature/tools.allow/system_prompt）
- Create: `platform/app/tools/catalog.py`（TOOL_CATALOG：name→{tool,risk}，含域.动作校验）
- Create: `platform/app/agents/__init__.py`、`registry.py`（加载/校验/构建缓存 + CRUD 写 yaml + .versions 备份）
- Modify: `graph.py` build_agent(spec)（工厂签名不变、实现按配方）；`api/chat.py`（请求带 agent 名，默认 mall-user）
- Create: `platform/app/api/agents.py`（GET 列表 / GET 详情 / PUT 保存（备份旧版）/ POST 新建 / DELETE）
- Test: `tests/test_registry.py`（加载校验：工具不存在→报错；只读引用 write→报错）、`tests/test_agents_api.py`（CRUD with tmp dir）

### Task 3: LiteLLM 上线

**Files:**
- Create: `deploy/litellm/docker-compose.yml`（ghcr.io/berriai/litellm，14000，mem 512m）+ `litellm-config.yaml`（GLM 走 OpenAI 兼容端点 `open.bigmodel.cn/api/paas/v4`，model openai/glm-4.7）+ `.env`（master key）
- Modify: `platform/.env`（llm_provider→openai、base_url→`http://192.168.6.97:14000/v1`、key→LiteLLM virtual key 或 master）
- **镜像注意:** ghcr.io 不在加速列表 → 预案：本地拉取+save/load（老路线）
- **验收:** 对话照常 + LiteLLM 日志可见请求与 token 统计 + 响应头 x-litellm-*；platform 直连 GLM 的配置注释保留（一键回退）

### Task 4: React 控制台（在此任务开工前单独出细化计划）

console/ 工程（Vite+React+TS），按 v3 原型五个视图，调 platform 的 /api/agents 与 /api/chat。依赖 Task 2 的 API 形态定型。

### Task 5: 运营助手 + 业务表补齐 ✅（2026-12-03 完成，含计划外修复：SSE 翻译层 bug——create_agent 模型节点非流式导致 on_chat_model_stream 从不触发，改 stream_mode="messages"；复盘见 docs/notes/07）

- MySQL 补表：user/address/cart/order/order_detail/order_logistics/pay_order（按 PO 翻译）+ 种子用户
- 新工具：cart.list/order.get/order.create（写+确认）/stats.sales（运营端统计可先用 /items/page 聚合模拟）
- `agents/mall-ops.yaml` 注册第二个前台 → 验证"零代码接入"

### Task 6: 阶段 1 验收

两前台零代码接入演示 · 悬浮窗全链路 · LiteLLM 流量切轨 · 资源体检 · 收官文档。

---

## 风险预案
- ghcr.io 拉取失败 → 本地中转（已验证路线）
- 服务器 python < 3.10 → miniconda 静态安装到 ~/txh_dev/agentdock/
- portal 多页面注入遗漏 → 写注入脚本遍历 html 文件统一处理
