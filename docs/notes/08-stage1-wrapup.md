# 08 · 阶段 1 收官：中台成形（2026-12-03）

> 验收标准回看：**"注册新 Agent 零代码改动跑起来"** —— 达成，且是当场直播式达成的。

## 一、验收记录（六项全过，证据可复演）

| # | 验收项 | 证据 |
|---|---|---|
| 1 | **零代码接入** | `POST /api/agents` 注册 mall-faq（纯复用 item.search，零新代码零重启）→ 30 秒后直接对话成功 → DELETE 清场。注册即接入，文件即真相 |
| 2 | 悬浮窗全链路 | 商城 18081 页面气泡在位（截图确认）+ 经 nginx `/agentdock/` 反代的 SSE 真实对话（表格回答完整透传） |
| 3 | 双前台运行 | mall-user（导购：查车/改价提醒/确认下单）+ mall-ops（运营：销量 Top3+estGmv 口径+建议）各自 E2E 通过（docs/notes/07） |
| 4 | LiteLLM 流量切轨 | 网关日志见成对的 `/v1/chat/completions 200`（每对话两轮模型调用），模型流量 100% 过闸 |
| 5 | Langfuse 追踪 | ClickHouse events_core 近 1 小时 38 事件，last_event 时刻与对话吻合 |
| 6 | 资源体检 | 见下表，与阶段 0 基线同量级，全部容器在限额内 |

## 二、资源基线对比（阶段0 → 阶段1收官）

| 项 | 阶段0 基线（notes/05） | 阶段1 收官 | 说明 |
|---|---|---|---|
| 容器（14 个） | ~5.5 GiB | **6.51 GiB** | +LiteLLM(0.69G+DB 0.05G)、MySQL/ClickHouse 自然增长 |
| Java 六服务 | ~5.6 GiB | **6.57 GiB** | 实跑后 Feign/Seata/JIT 预热，RSS 沉淀；单服务约 1.1G（-Xmx256m，堆外 2.5~3 倍规律不变） |
| platform | — | **0.12 GiB** | Python venv，一个 uvicorn |

全套 AgentDock ≈ 13.2 GiB，跑在 251G 共享机上，占比 ~5%。

## 三、阶段 1 交付总览（Task 0→6）

- **Task 0** platform 服务器化（venv 直跑，同 Java 运维心智）
- **Task 1** 悬浮窗进商城（自包含 widget + nginx 同源反代绕 CORS + SSE 三事件）
- **Task 2** registry + 接入契约 v1（agents/*.yaml、runtime 字段、CRUD、.versions 备份、fail-closed 校验）
- **Task 3** LiteLLM 上线（供应商切换首考通过：anthropic→openai 只改 .env）
- **Task 4** React 控制台（五视图全真后端；含 #root flex 布局 bug 的教训 docs/notes/06）
- **Task 5** 运营助手 mall-ops + 7 表 + 4 工具 + 网关 JWT（含 SSE 事件不响排障 + 缺陷活体复现 docs/notes/07）
- **Task 6** 本次验收 + 本收官文档

**测试资产**：28 个单测全绿（工具层 respx 打桩 / API 层 FakeAgent / registry 契约校验）。

## 四、面试叙事：这个阶段怎么讲（30 秒版）

"我把一个开源商城微服务改造成了 **Agent 中台**：模型流量统一过 LiteLLM 网关（预算/切换/观测一把抓），
Agent 定义是**声明式注册包**（yaml 文件，新 Agent 注册零代码、带版本备份和 fail-closed 校验），
业务调用全部过 Spring Cloud Gateway 的真实 JWT 鉴权链，双前台（导购/运营）共享一个工具目录，
写操作（下单）在提示词层强制人工确认 + 平台侧 risk 红标。上线过程中排掉一个框架级 SSE bug
（create_agent 模型节点非流式导致事件从不触发），还复现了原项目'取消订单不恢复库存'的缺陷
——这是我下一步用压测驱动改造的基线。"

每句话背后都有真实操作记录（notes/02~07），追问到哪层都接得住。

## 五、阶段 2 展望（按 spec 路线，不提前引入）

1. **Locust 压测**打 SSE 长连接 + 工具并发 → before/after 报告（高并发叙事的主战场）
2. **会话持久化**（Redis checkpointer）→ 修掉"两轮确认走不通"（无记忆单轮是当前下单确认的妥协）
3. **L2 端点注册**：接一个真实外部 Agent（pen-agent 模式）验证异构三层模型
4. 真 token 级流式（自定义流式模型节点，SSE 粒度从"整块"到"逐字"）

## 考点（收官自检）

- "零代码接入"的边界在哪？——Agent 级零代码（yaml 即接入）；**工具级仍是代码**（目录是平台资产）。阶段 2 若要工具也零代码，就是 OpenAPI/tool-schema 自动注册的事了
- 为什么 mall-faq 删了不留着？——注册表只放"生产前台"，演示用完即清；但 .versions 历史证明 registry 的备份纪律
