# AgentDock — Agent 中台设计文档（v1）

> 工作名 AgentDock（"停泊即接入"），可改。定位：个人学习项目，基于开源组件自研集成层。
> 本文档是施工图纸：所有开发对照本文进行，变更需先改文档。

---

## 1. 项目定位

### 1.1 一句话定义（2026-12-03 愿景升级：Agent Hub）

> **AgentDock：一个 Agent Hub——托管和注册任意单/多 Agent（托管运行 / 端点注册 / A2A 协议），在前端组装其提示词、工具与技能，并对任意 Agent 执行流量治理与评测。电商导购是首个入驻场景。**

原中台定义仍然成立（是其子集）：业务方注册一个 Agent（prompt、工具清单、配额、评测集），平台负责运行、流量治理与质量门禁。仓库存三类资产：**Agent 定义**（配方或端点）、**可复用部件**（工具/skill/提示词模板）、**评测资产**（数据集/断言器）；前端组装=把部件装配进定义。多 Agent 支持 supervisor/swarm 拓扑（注册包 type 字段）。

**异构接入三层模型**（"任何框架写的 Agent 都能进"的实现路径）：
- L1 托管运行：平台跑 Agent（build_agent），控制力最强——**L1 内部同样不绑定单一框架**：注册包 `runtime` 字段声明运行时（langchain-v1 / 手搓 / 各家 Agent SDK / 包装运行时），平台按运行时适配器构建，统一暴露 astream_events 事件流接口（2026-12-03 用户原则）；
- L2 端点注册：Agent 跑在别处，平台持端点+契约（工具面/评测集/配额），流量层代理——pen-agent 模式，阶段 2 落地；
- L3 协议标准：A2A/Agent Card 自描述对接——启明星辰已有实战经验，阶段 3+ 视需要。

**节奏纪律：愿景定方向、路线图定节奏**——每次扩展必须被"真的接进一个新 Agent"验证，不做空转平台；阶段 1 计划不受影响。

类比：业务中台沉淀交易/商品能力供多前台复用；AgentDock 沉淀模型接入、流量治理、运行时、评测能力供多个 Agent 复用。Agent 是"应用"，中台是"底座"——AI 时代的应用服务器 + 网关 + 监控 + 测试体系。

### 1.2 项目身份（诚实声明）

- 个人学习项目，商城部分基于开源微服务商城（hmall）二创改造，AI 与评测部分自研；
- 高并发场景由压测工具（Locust）构造，所有优化有 before/after 数据；
- 做它的动机有真实出处：实习期间 agent 服务上线后遇到的 token 成本、并发上限、模型切换、质量验证问题。

### 1.3 简历叙事（示例条目）

> **AgentDock — AI 应用流量与质量中台**（个人项目，商城部分二创自开源微服务项目）
> - 设计 Agent 接入契约（注册包：prompt/工具/配额/评测集），实现两前台零代码改动接入，验证平台可插拔性
> - 基于 LiteLLM 构建 LLM 流量治理：token 令牌桶、按 Agent 配额隔离、模型分级路由与 failover；Locust 构造千级并发 SSE 会话，压测后 p95 / 降级率 / 成本数据量化优化效果
> - 自研评测管线：评测集 + 数据库终态断言 + 轨迹校验 + LLM-as-judge 三层判定，作为 prompt/模型变更的回归门禁；压测中在线采样评测，输出"流量涨 N 倍任务成功率不塌"报告
> - 自托管 Langfuse 全链路 trace 与 token 成本核算

预期拷打问题与答案要点：
- **"为什么个人项目敢叫中台？"** → 中台的核心是复用与隔离，我以两个真实前台 + 资源隔离证明，不靠规模；规模从来不是学生项目的强项，机制正确才是。
- **"AI 高并发和传统高并发区别？"** → 上层：LLM 是慢资源（秒级）+ 贵资源（按 token），限流单位从 QPS 变 token/min，需降级与模型分级；下层：Agent 工具调用最终传导为对业务后端的经典并发压力（超卖/缓存/幂等），两层都要治理。
- **"Agent 怎么评测？"** → 三层判定：DB 终态断言（确定性）、工具调用轨迹校验（权限与顺序）、LLM-as-judge（回复质量）；变更必须过评测集才发布（回归门禁）。

### 1.4 与既有经历的关系

- **ColdCodeAgent 互补**：那是 Agent Harness 本体（单机版），AgentDock 是 Agent 的基础设施（平台版），两份简历项目覆盖 Agent 生态两层；
- **启明星辰经验迁移**：异步子 Agent、按角色装配工具、护栏、checkpoint、Langfuse 评测方法论 → 只移植模式，**严禁拷贝公司代码**（红线）；
- **vds 评测方法论移植**：确定性 grader + LLM-as-judge + rubric 隔离 + 无效运行标记 + 冻结输入回归，全部以独立实现落地。

---

## 2. 总体架构

### 2.1 全景图

```
用户（浏览器/APP）
   │ ① 普通请求（浏览/下单/支付）          ② AI 会话（SSE）
   ▼                                        ▼
┌─ 商城（Java，业务后台）─┐      ┌─ AgentDock（Python，中台）────────────┐
│ nginx → hm-gateway      │      │ SSE 网关（自研，会话/鉴权/长连接治理）  │
│  → user/cart/item/      │◄─────│ Agent 运行时（LangGraph/LangChain v1）│
│    trade/pay 微服务     │ ④工具 │   ├─ 前台A：商城用户端助手              │
│ Redis/RabbitMQ/Seata/   │ 调用  │   ├─ 前台B：商城运营端助手             │
│ MySQL/Nacos             │      │   └─ 工具目录 + 护栏 + 幂等注入        │
└─────────────────────────┘      │ LiteLLM（LLM 流量：路由/限流/预算）    │
                                 │   └→ DeepSeek/OpenAI/Qwen API         │
                                 │ Langfuse（trace/成本，自托管）         │
                                 │ 评测子系统（评测集/门禁/采样）          │
                                 └───────────────────────────────────────┘
```

关键连接：**④ 工具调用 = 普通 HTTP 请求打回商城接口**（带用户 JWT）。AI 流量最终传导为商城的经典高并发压力——两层治理焊在一起。

### 2.2 三层职责

| 层 | 内容 | 实现载体 |
|---|---|---|
| 接入与流量层 | SSE 会话管理（心跳/假死/断线重连）、用户级鉴权、token 令牌桶、按 Agent 配额与优先级隔离、降级 | 自研 SSE 网关 + LiteLLM |
| 运行时层 | Agent Loop、按注册装配工具、护栏强制（readonly/高危确认）、上下文与压缩、幂等键注入 | LangGraph + LangChain v1，自研装配逻辑 |
| 质量与运营层 | 评测管线（门禁）、在线采样评测、Langfuse trace、token 成本核算 | 自研评测子系统 + Langfuse |

### 2.3 前台业务（两个）

1. **mall-user-assistant（用户端助手）**：商品咨询/推荐、查订单与物流、解释异常、发起售后；写操作（下单/售后）需用户确认。
2. **mall-ops-assistant（运营端助手）**：面向 admin 端的数据问答（销量/库存/订单统计）、报表查询；只读工具为主，模型档位与配额与前台 A 不同——证明隔离与复用。

**前台拆分的演进原则**：v1 用户端助手为单体（工具面 6~8 个，不过载）。出现以下**证据**才拆分为"路由 + 专业 Agent（购物/订单/售后）"：①评测显示特定领域任务成功率显著低于其他领域；②Langfuse 显示工具描述+领域知识把上下文 token 撑到高位；③某领域需要独立配额/模型档位/评测集。拆分动作本身即平台价值的展示——新增 Agent 只是多注册一个包，平台代码零改动。

---

## 3. 技术选型

| 层 | 选型 | 理由 | 自研部分 |
|---|---|---|---|
| 业务后台 | hmall 微服务改造 | 已有基础；高并发考点载体 | 去教程化 + 加固 |
| Agent 运行时 | LangGraph + LangChain v1（Python 3.12） | 与启明星辰同栈，经验直接复用 | 接入契约、装配逻辑、护栏 |
| LLM 流量 | LiteLLM Proxy（docker） | virtual key/预算/TPM 限流/路由/fallback/记账全有，Python 同栈可读源码 | SSE 会话网关薄层 + 配额映射 |
| 评测/可观测 | Langfuse 自托管（MIT） | 熟手；无限量；数据自主；支撑长周期回归对比 | 领域 grader 与门禁流水线 |
| 压测 | Locust（Python） | SSE 原生支持，脚本即代码 | 场景脚本 + 报告 |

**否决记录**：整体采用 Coze Studio / Dify（部署开源软件 ≠ 自研，与烂大街商城同性质；仅作架构参考书读）；LangSmith（免费 5k traces/月 + 14 天保留撑不过一次压测，数据出境，闭源不能自托管，与实习经历断裂）；Spring AI（用户技术主线为 Python）；Bifrost（Go、K8s 极致性能取向，与 Python 技术栈不匹配，作为网关选型对比项保留在叙事中）。

**时效性复查（2026-12-01 第二轮调研）**：① Coze 专业版 2026-05-30 停服、企业版 2026-11-30 停售——"否决采用 Coze"被事实验证，且成为面试弹药（低代码 Agent 平台被大模型能力抹平，代码优先的 Agent 工程才抗周期）；② LangChain/LangGraph v1.x 仍为业界主流（月安装 6650 万，AutoGen 进入维护模式），选型维持；③ LiteLLM 仍是 Python 阵营 LLM 网关首选（生态最广 100+ 供应商），性能派新贵 Bifrost 为 Go/K8s 取向，不匹配本 Python 栈；④ Langfuse 仍 MIT 可自托管（2026-01 归属 ClickHouse 公司），v4 已发布，本项目从零部署最新官方 compose，无迁移负担；⑤ 经查 2026 年活跃开源"Agent 平台"（Dify/n8n/Langflow/CrewAI/OpenHands/AutoGPT Platform）中不存在可整套套用的"通用多租户 Agent 运行中台"开源模板——确认"拼装成熟组件 + 自研集成层"路线与项目空窗价值。架构阅读清单：AutoGPT Platform（平台化形态最接近）、Dify（服务器上现成）、OpenHands（与 ColdCodeAgent 呼应）。

---

## 4. 接入契约 v1（骨架）

### 4.1 Agent 注册包（agent.yaml）

```yaml
apiVersion: agentdock/v1
metadata:
  name: mall-user-assistant
  owner: tangxianhui
model:
  tier: standard            # lite | standard | premium → 映射 LiteLLM 路由
  fallbackTier: lite        # 过载降级档
quota:
  tpm: 60000                # tokens/min → LiteLLM virtual key
  dailyBudgetCNY: 5
  maxConcurrentSessions: 50 # 中台准入控制
tools:
  allow: [item.search, item.get, cart.list, order.create, order.get, aftersales.create]
guardrails:
  readonly: false           # 中台强制：true 则 write 工具直接拒绝执行
  requireApproval: [order.create, aftersales.create]   # 高危操作 SSE 回确认事件
context:
  systemPrompt: ./prompts/system.md
  maxHistoryTurns: 20
eval:
  dataset: ./eval/dataset.yaml
  gate: blocking            # 不过评测不许发版
ingress:
  path: /assistants/mall-user
  auth: jwt-user            # 只能以当前用户身份调工具
```

### 4.2 工具目录（Tool Registry，平台侧维护）

工具 = 商城 REST API 的受控封装：`name / backend / 入出参 schema / risk(readonly|write) / idempotency(auto)`。Agent 只能从目录勾选，`admin.*` 默认不对前台 A 开放。工具执行统一由中台代理发起（注入 JWT、幂等键、trace），Agent 侧拿不到原始凭据。

### 4.3 权限与安全模型

- **不信 prompt 信代码**：readonly、allow 列表由中台在执行层强制，模型越权请求直接拒绝并记 trace；
- 用户身份透传：工具调用带当前用户 JWT → 商城天然只允许操作本人数据；
- 高危写操作（下单/售后）双保险：requireApproval 确认事件 + 幂等键防重复。

### 4.4 生命周期

注册（schema/工具存在性/评测集合法性校验）→ 试运行（低配额 shadow）→ 发布（评测门禁）→ 变更（新版本重新过门禁）→ 下线（拒新会话，存量会话自然结束）。v1 只做注册/发布/变更。

### 4.5 责任边界

安全与稳定相关（鉴权/限流/护栏/幂等/trace）全部在中台强制；业务相关（prompt/工具选择/话术/评测集）全部在注册包。

---

## 5. 商城改造

### 5.1 去教程化（以不影响既有后端为前提）

- **暂不改包名、不重组 Java 目录、不删除 hm-service 遗留**（2026-12-01 决定）：项目本就如实声明"商城部分二创自开源项目"，早期大改只引入回归风险；GitHub 发布前再评估；
- 新增能力以新顶层目录并列加入：`platform/`（中台）、`eval/`、`loadtest/`、`docs/`——Java 侧零改动；
- README/架构文档以 AgentDock 语境重写（纯文档动作）；建库 SQL 纳入仓库（从教程公开渠道获取或旧虚拟机导出）——必需项，与改名无关。

### 5.2 缺陷改造清单（动机 = Agent 并发工具调用打穿业务面）

| # | 现状（文件） | 改造 |
|---|---|---|
| 1 | 扣库存无 `stock>=num` 条件（item-service `ItemMapper.java:19`） | SQL 条件兜底 + Redis 预扣 + 压测验证不超卖 |
| 2 | 取消订单不恢复库存（`OrderDelayMessageListener.java:41` TODO） | 补偿逻辑 + 事务消息/本地消息表 |
| 3 | 商品查询无缓存 | Cache Aside + 穿透/击穿/雪崩防护 |
| 4 | 下单 4 次同步 Feign 串行 | 并行化 + 评估异步化 |
| 5 | 支付成功 MQ 发送失败仅打日志 | 本地消息表兜底 + 对账 |
| 6 | 无下单幂等 | 幂等键（与中台注入的幂等键衔接） |
| 7 | Sentinel 仅 cart 接入 | 全服务接入限流/熔断 |
| 8 | ES 半成品 | 暂缓；搜索走 MySQL，评测阶段再评估 |
| 9 | 延迟消息 10s 写死 | 配置化 |
| 10 | 无压测无指标 | 阶段 2 全量补齐 |

---

## 6. 高并发：压测驱动的迭代方法

**原则：本节列的是"预期问题域 + 观察指标"，不是实施清单。** 除三个架构性钩子——Langfuse trace 埋点、LiteLLM 配额计量、幂等键注入（便宜且事后难补）——从阶段 0 就位外，一切性能机制（Redis 预扣、缓存策略、降级链路、多 Agent 拆分）都在压测暴露问题、定位瓶颈之后才设计。迭代循环：

> 实现基本能力 → 功能测试与评测 → 压测暴露问题 → 定位瓶颈 → 针对性设计与实施 → 复测验证（before/after）→ 循环

（此循环即迭代式/演进式架构；CI/CD 是其自动化形态——7.3 的评测回归门禁就是面向 AI 资产变更的 CI。）

### 6.1 AI 层问题域（新知识，项目差异化主体）

- 预期问题：SSE 长连接堆积/假死、token 配额争抢与饥饿、上游模型限流/宕机、长会话上下文膨胀；
- 候选手段（问题出现再启用）：心跳与假死检测、会话状态外置 Redis 支持断线重连、配额排队与降级链（fallbackTier → 模板话术）、意图分级路由、上游 failover；
- 观察指标：并发会话数、p95 首字/完整延迟、降级触发率、token 成本/千会话、上下文 token 峰值。

### 6.2 商城层问题域（经典考点，承接上层流量）

- 预期问题：超卖（现有 SQL 已知缺陷，压测必现）、缓存击穿/穿透、重复下单、MQ 堆积、DB 连接池耗尽；
- 候选手段：Redis 预扣 + Lua + SQL 条件兜底、缓存三件套、幂等键、削峰、Sentinel；
- 观察指标：QPS/RT/错误率/超卖数/DB 连接池水位。

### 6.3 压测方案（Locust）

场景：①基准（100 并发会话）②洪峰（阶梯加至 1000）③长稳（浸泡）④混合（AI 会话 + 人类下单）。产出 before/after 对比报告（数据进 `loadtest/reports/`）。

---

## 7. 评测体系

### 7.1 评测集格式（eval/dataset.yaml）

每条用例：自然语言指令 + 前置状态 setup（造数据）+ DB 终态断言（order 表记录/金额/状态）+ 轨迹约束（允许的工具序列）+ rubric 引用。v1 每前台 30~50 条，覆盖读/写/异常/越权四类。

### 7.2 三层判定

1. **DB 终态断言**（确定性，权重最高）：直连 MySQL 断言结果，不信 Agent 自述；
2. **轨迹校验**：工具调用序列合法、无越权、无死循环；
3. **LLM-as-judge**：回复质量/幻觉/语气（judge 模型与被测模型分离，rubric 与被测 Agent 隔离）。

无效运行标记（环境异常/数据污染）不进统计——移植 vds 方法论。

### 7.3 回归门禁

prompt/模型/工具变更 → 跑全量评测集 → 关键指标（任务成功率/越权数/成本）不劣化才允许发布；结果归档 Langfuse Experiment，支持跨版本对比。

### 7.4 与压测联动

洪峰压测中在线采样评测（抽 5% 会话跑轻量判定），输出"流量涨 N 倍，任务成功率 97%→不塌"报告——同时回答高并发与评测两个拷打点。

---

## 8. 演进路线

| 阶段 | 内容 | 验收标准（可演示） |
|---|---|---|
| 0 最小闭环 | 商城上服务器跑通；裸 Agent（FastAPI+LangGraph）调 1 个查商品工具；Langfuse 部署并见 trace | 浏览器问→Agent 查商品→流式回答，trace 可见（**已完成 2026-12-03**，验收证据 docs/notes/05） |
| 1 中台成形 | LiteLLM 上线；接入契约 v1；两前台注册接入；SSE 流式 + 高危确认；**控制台前端**（React+TS，按 `docs/design/console-mockup-v3.html` 定稿原型：无顶栏/5导航/会话归属智能体/抽屉编辑器/工具矩阵，设计规则见 `docs/notes/04-控制台设计.md`） | 注册新 Agent 零代码改动跑起来（**已完成 2026-12-03**，验收：API 注册 mall-faq → 30秒后即对话；收官记录 docs/notes/08） |
| 2 高并发 | Locust 压测暴露瓶颈；商城加固（超卖/缓存/幂等）；配额/降级调优 | before/after 压测报告 |
| 3 评测 | 评测集 + 三层判定 + 回归门禁；压测在线采样 | 门禁拦住一次故意劣化的 prompt；"质量不塌"报告 |

每阶段独立可停；阶段 2/3 内部按"压测 → 定位 → 改造 → 复测"小循环推进，可能多轮；先跑通再优化，禁止提前引入下一阶段的复杂度。

---

## 9. 部署与环境

### 9.1 服务器约定（node2 / 192.168.6.97，共享机，铁律）

- **只在约定单一目录内写入**：`~/txh_dev/agentdock/`（已确认），目录外零写入；
- **绝不触碰他人服务/容器/卷/数据**，不做任何"清理建议"之外的操作；
- 所有容器：独立 compose 项目名 `agentdock-*`、限内存（mem_limit）、日志上限。

### 9.2 端口规划（避开 3306/6379/9200/8080/11000 段占用）

MySQL **13306** / Redis **6380** / RabbitMQ **5672+15672** / Nacos **8848** / Seata **8091** / LiteLLM **14000** / Langfuse **13000** / 中台 SSE 网关 **15000** / Locust Web **12899**；商城侧因端口冲突避让：hm-gateway **15280**（原 8080 被占）、item/user/cart/trade/pay 实际为 8081/8084/8082/8085/8086（2026-12-02 核实均空闲，无需改）。

### 9.3 本地开发

Windows 本机：IDEA + Java 服务（-Xmx256m，日常调试在本机起）+ Python venv；远端：中间件 + Langfuse + LiteLLM + 压测机 + 演示环境（阶段 0 验收时 Java 服务以 jar 在服务器起跑，供压测与演示）。SSH 经 `python C:\Users\97653\.ssh\sshx.py`（共享盘 777 导致 StrictModes 拒公钥，paramiko 密码方案）。

---

## 10. 风险与约束

1. **公司代码红线**：启明星辰 vds 只参考模式，所有实现独立重写；
2. **共享服务器礼仪**：见 9.1，写操作逐项经用户批准；
3. **LLM 费用**：DeepSeek 为主（便宜），日预算封顶（quota.dailyBudgetCNY），压测用 mock 模型档（LiteLLM mock 供应商）控制成本；
4. **时间预算**：2~3 个月量级，阶段 0 目标 1~2 周；
5. **复杂度闸门**：每阶段验收前不加下一阶段特性；接入契约字段只在需要时增加。
