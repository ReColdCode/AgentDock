# 成长笔记 03：platform 分层设计与多 Agent 结构（设计定稿）

> 设计要回答的唯一问题：**怎么组织代码，让阶段 0 的"一个能跑的 Agent"长成阶段 1 的"多租户平台"，而不用重写。**
> 标准：阶段 1 的每个新能力落进来是"加文件/改配置"，不是"改骨架"。

## 1. 四层骨架与依赖方向

```
app/
├── api/       接口层：HTTP/SSE 边界翻译（对应 Java 的 Controller，但更薄）
├── agent/     编排层：Agent 组装与运行循环（对应 Service）
├── tools/     能力层：外部系统的受控封装（对应 Feign Client + DTO）
├── obs/       横切层：Langfuse 埋点（对应 AOP/探针，零侵入可插拔）
├── config.py  基座：配置注入（对应 application.yaml + @ConfigurationProperties）
└── main.py    组装根
```

**铁律**：依赖只能向下（api→agent→tools→config）；tools 不知道 agent 存在（才能单独测试复用）；obs 是横切，不承载业务。

## 2. 每层决策与模式

| 层 | 模式 | 关键决策 | 被否备选 |
|---|---|---|---|
| config | 单例+注入 | pydantic-settings 类型化配置；`deepseek_base_url` 是配置→**阶段1切LiteLLM零代码**（为变化留缝） | 完整 DI 容器（过度设计） |
| tools | **适配器** | 每个=给LLM的schema+给机器的实现+序列化输出；控制暴露面 | 让 LLM 直接调 REST（无schema/无治理） |
| agent | **工厂** | `build_agent()` 全项目唯一组装点；阶段1变 `build_agent(spec)` 签名不变 | api 直接 new 模型（组装逻辑散落） |
| api | 薄门面 | 只做解析/调用/翻译SSE；不写业务 | — |
| obs | **观察者** | 挂 LangChain callbacks，没 key 返回 None 照常跑 | 到处插桩（侵入） |

## 3. SSE 事件协议（先定死的对外契约）

| 事件 | 载荷 | 用途 |
|---|---|---|
| session | `{"session":"<id>","agent":"<name>"}` | **首事件（P1）**：服务端会话 id 回传——前端握手记住，后续连续对话 |
| delta | `{"delta":"文本片段"}` | 流式回答 |
| tool | `{"tool":"item.search","args":{...}}` | 前端🔧显示 + **阶段3评测的轨迹数据源** |
| done | `{}` | 终界 |

> P1（2026-12-03）协议从三事件扩为四事件；会话唯一真相源 = 平台库 agentdock
> （决策①：不用 checkpointer/Redis，分页/评测/CLI 化都要求会话是规整表资产）。

## 4. 两个横贯选型

- **全异步**：SSE 长连接下同步=一请求一线程；异步=事件循环单进程扛千级连接。不用异步，阶段2压测前要重写半个项目。
- **阶段0无会话状态**：多轮记忆是阶段1的活，LangGraph checkpointer 天生支持外置 Redis，缝已留好。

## 5. 多 Agent 的目录结构（阶段1核心问题的答案）

**原则：工具属于平台（按业务域存放+目录注册），Agent 属于配置（注册包勾选工具）。**

```
tools/
  items.py    # 商品域: item.search, item.get     ← 阶段0就有，按域命名
  carts.py    # 购物车域 / orders.py / ops.py     ← 阶段1增量
  catalog.py  # 工具目录: 名字→定义(含 risk: readonly/write 标注)
agents/
  registry.py # 加载注册包→校验(工具存在?只读Agent引write工具?启动即炸)→按配方组装
specs/
  mall-user.yaml / mall-ops.yaml  # 注册包=接入契约
```

- 新增 Agent=加 yaml 零代码；新增工具=域文件加函数+登记
- 为什么不按 Agent 归属组织工具：①重复 ②无法统一治理（write 审批/幂等注入需要统一挂点）③工具名"域.动作"即命名空间
- **与 hm-api 同构**：工具目录=hm-api（共享契约），注册包=各业务方配置。契约共享、实现分离是平台化通用结构
- catalog 第二职责：工具声明鉴权上下文（user-jwt/ops-token），Agent 拿不到原始凭据——"不信 prompt 信代码"

## 6. 与 vds 中间件体系的关系（装配期 vs 运行期）

```
L0 固定装配        build_agent() 写死工具表              ← 阶段0
L1 配置化装配      registry+spec 启动期解析               ← 阶段1
L2 运行期动态构建  每轮按上下文构建工具闭包,横切治理统一挂点 ← vds ConfigAwareToolMiddleware
L3 工具按需发现    只给元工具(search_tools/get_tool),渐进披露 ← vds ToolCatalogMiddleware
```

vds 中间件基于 LangChain v1 `AgentMiddleware`（wrap_model_call/工具注入钩子，责任链）；我们阶段1的护栏/幂等/上下文压缩将来就写成这种中间件——技术栈无缝衔接。

**术语辨析**：消息中间件(RabbitMQ)=基础设施；Web中间件(FastAPI middleware)=流量责任链；Agent中间件(LangChain AgentMiddleware)=行为责任链。同一项目三种都会出现，各管一层。

## 7. 测试金字塔

```
E2E(真实LLM+真实商城,少而慢)
api单测: FakeAgent注入假事件流→验SSE格式(快)     ← 工厂模式使然:换工厂返回值即隔离LLM
tools单测: respx桩掉HTTP→验翻译逻辑(快,不依赖环境)
```

## 我的理解（自己填）

-
-
