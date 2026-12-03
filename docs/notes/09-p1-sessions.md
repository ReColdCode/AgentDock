# 09 · P1 会话与记忆——决策复盘与三个真实翻车现场

> 2026-12-03 · P1 从计划到上线一天完成，但"一天"里踩的坑比写代码本身值钱。
> 本笔记核心：两个用户参与的设计决策 + 三个翻车现场的根因与修法。

## 一、设计决策复盘（用户拍板的两个）

**决策①：会话存储 = MySQL 单一真相源（方案 A）**
- 被否的备选：B（Redis checkpointer 唯一真相——列表没法分页、缓存级可靠性）；
  C（双写+对账——两条写路径自带不一致窗口，当前规模自找麻烦）
- 关键认知：**会话是平台资产**，要可分页、可评测、将来可 CLI 化，规整表才配；
  checkpointer 的 blob 是 LangChain 私有格式，谁也读不了
- 附带澄清：LangGraph 官方生产 checkpointer 本来就是数据库（Postgres）——
  "checkpoint 写库"的直觉正确，Redis 版存在但按内存计价装快照 blob 是奢侈
- 历史回放只装 user/assistant 文本对（最近 20 条）：工具明细存表不进上下文
  （助手文本已含结果摘要，全量回放纯烧 token）

**决策②：同会话并发 = 按会话串行（asyncio.Lock）**
- 会话天然是时间线，并行插话本就语义错乱；单进程锁够用，多实例升 Redis 锁（P6）

## 二、翻车现场一：中断落库被"取消风暴"杀死（最有价值的一个）

**设计**：用户消息请求即写；助手+工具在 SSE 流结束的 finally 里落库；
客户端断开（GeneratorExit）也保半截回答。

**现场**：验收时用 `head -c` 截断 curl（= 客户端中途断开），第一轮的助手回答、
第三轮的工具明细**全部丢失**——messages 表只剩 user 行和个别 tool 行。

**根因**：uvicorn 对断开连接的处理不是优雅的 aclose，而是**取消整个处理任务**。
`finally` 里的裸 `await append_messages(...)` 跟着被取消——设计文档里"中断也落库"
只在优雅关闭下成立，硬取消下是空头支票。

**修法**（标准姿势）：
```python
await asyncio.shield(asyncio.ensure_future(store.append_messages(sid, rows)))
```
`ensure_future` 先把落库任务**挂上事件循环**（不再依赖外层任务活着），
`shield` 让外层取消不传导进去。测试钉死：消费到第一个 delta 后 `aclose()`，
断言半截文本和工具明细都在。

## 三、翻车现场二：pydantic-settings 的环境变量名匹配

**现场**：.env 里写了 `PLATFORM_DB_URL=...`，Settings.db_url 就是读不到
（dotenv 解析正常、值就在那）。

**根因**：pydantic-settings 按**字段名**匹配环境变量（`db_url` ← `DB_URL`，
大小写不敏感），`PLATFORM_DB_URL` 跟 `db_url` 对不上。之前所有变量能用
纯粹因为名字恰好一致（`llm_base_url` ← `LLM_BASE_URL`）。
**教训：配置字段名就是环境变量契约，起名别自由发挥**（或显式配 alias）。

## 四、翻车现场三：测试挂死（TestClient 的多事件循环马戏）

**现场**：并发串行测试用两个线程共用一个 TestClient 跑 SSE——全量测试 180 秒挂死。

**根因双重**：①httpx 的同步 Client **非线程安全**（连接池可死锁）；
②TestClient 每个请求在**独立的事件循环**里跑 app，`asyncio.Lock` 绑定首次
获取它的循环，跨循环等待 = 未定义行为。

**修法**：并发语义改为**同循环直测**——pytest-asyncio 里 `asyncio.gather` 两个
`_sse()` 生成器，断言 FakeAgent 的 enter/exit 严格不交错。测的是锁的属性，
不陪 HTTP 层的马戏团玩。

## 五、DDL/DML 权限分离（部署时的正确拦截）

应用账号 `agentdock_app` 只授 agentdock.* 的 SELECT/INSERT/UPDATE/DELETE，
首次启动 lifespan 建表被拒（CREATE denied）——**这是对的**：应用运行时持 DDL
权限 = SQL 注入一旦发生可改表结构提权。修法：root 一次性 bootstrap 建表
（`bootstrap-tables.sh`），应用账号永远 DML。生产对应物：迁移工具用管理员跑。

## 六、验收证据

- 三轮对话完成确认下单：搜/荐（多步自适应换关键词）→ 复述请求确认 → "确认"→
  order.create 雪花订单 `2128425145386442754`（399 元；再次被延迟关单 status=5，
  "取消不回库存"缺陷依旧——P6 的靶子）
- 完整流全量落库：user/assistant/tool 三类齐
- 会话 API：列表（title=首条消息前 20 字）/详情/重命名/删除全通
- 控制台：真实会话双条显示；悬浮窗：session 存 localStorage + ⟳ 新对话
- 测试 48 全绿（新增 13：模型 2 + 服务 6 + chat 会话 7 + API 5，含中断落库）

## 考点（自己回答）

- `finally` 里的 await 为什么会被取消？GeneratorExit 和 CancelledError 的区别？
- shield+ensure_future 各自挡的是什么？只 shield 不 ensure_future 行不行？
  （提示：shield 包 coroutine 时会自动建 task——但外层取消后 shield 会立刻
  向外抛 CancelledError，任务继续跑；ensure_future 让"挂上循环"这件事显式化）
- 为什么测试环境用 sqlite 还能验证 MySQL 行为？什么情况下这个等价性会破？
