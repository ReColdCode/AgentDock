# 07 · Task 5 复盘：运营助手上线 + 一次教科书级的"事件不响"排障

> 2026-12-03 · 本任务交付：7 张业务表、5 个工具、第二个前台 mall-ops（零代码接入验证），
>外加一次计划外的 SSE 协议级 bug 修复和一个已知缺陷的活体复现。

## 一、交付清单（全部 E2E 真链路验收）

| 资产 | 内容 | 验收证据 |
|---|---|---|
| 表 | hm-user(user/address)、hm-cart(cart)、hm-trade(order/order_detail/order_logistics)、hm-pay(pay_order)，按 PO 逐字段翻译 | 中文字节级验证 E58C97… 干净 |
| 工具 | cart.list(ro) / order.get(ro) / **order.create(wr)** / stats.sales(ro) | 五工具真实调用全过 |
| 注册包 | mall-user 升级（+2工具+下单纪律）；**mall-ops 新增**（纯 yaml 文件，platform 零代码改动） | /api/agents 双前台 |
| 写链路 | order.create → 雪花订单号 2128385717947375617 落库 → Feign 扣库存(500→498)+清购物车 → 延迟消息自动关单 | 见下文缺陷复现 |

## 二、核心设计决策（面试可讲）

**1. 走网关 + 真 JWT，拒绝直连伪造头（方案A）**
Agent 是"特殊客户端"：登录换 JWT → 带 authorization 过 hm-gateway。业务流量过 hm-gateway、
模型流量过 LiteLLM——**双网关对称**，阶段 2 限流/观测两侧都有抓手。直连服务端口+伪造
`user-Info` 头虽省事，但绕过鉴权层是安全反模式。
**MallClient = 适配器模式**：登录、token 缓存、exp 提前 60s 刷新、401 重登重试恰好一次、
密码未配置 fail-closed——鉴权细节全部封装，工具层只写业务语义。

**2. 快照字段（cart/order_detail 冗余 name/price/image）**
下单/入车时刻的数据切片，商品后续改价改名不影响历史。CartVO 的 newPrice（现价）与
price（入车价）对比 → Agent 能主动提醒"你购物车的东西涨价了"（验收中真实生效）。

**3. `order.id` 不设自增（ASSIGN_ID 雪花）**
分库分表下 AUTO_INCREMENT 会撞号；雪花 = 时间戳+机器+序列，应用侧生成全局唯一。
验收订单号 19 位就是它。`order` 是 MySQL 关键字（PO 里 `@TableName("`order`")` 同理反引号）。

**4. `@EnumValue` 排坑**
PO 注释写"1正常 2冻结"，枚举源码是 FROZEN(0)/NORMAL(1)——**注释会骗人，源码不会**。
MyBatis-Plus 按 @EnumValue 的整数值映射，status 列 TINYINT。

## 三、SSE 排障实录（本任务最大的一课）

**症状**：mall-user 问购物车 → 只收到 `tool` 事件 + `done`，模型回答整体消失。日志无异常。

**排查路径**（三步定位，每步缩小一圈）：
1. **工具裸调**（脱离 Agent）→ 完美返回 → 排除工具/JWT/网关/DB
2. **探针1** `astream_events(version="v2")` 打印原始事件 → **整条流里一个
   `on_chat_model_stream` 都没有**，模型回答以整块 AIMessage 出现在 `on_chain_stream|model`
3. **根因**：当前 langchain `create_agent` 的模型节点内部走 `ainvoke`（非流式），
   token 级事件从不触发；我们的 SSE 翻译器只订阅这个从不响的事件 → 文本被静默丢弃

**探针2** 验证 `stream_mode="messages"` 的产出形状（3 个整块：调用轮/工具结果/回答轮）后，
翻译器改为：ai 块的 `tool_calls` → tool 事件（带参数，先于执行）、ai 块 content → delta。

**方法论**：
- "循环正常结束但产物消失" → 优先怀疑**订阅了不存在的通知渠道**，而不是业务逻辑
- 框架的"事件 API"不保证事件会发生——**用探针打原始流验证，别信文档**
- 真 token 级流式（自定义流式模型节点）留阶段 2；先保正确性再打磨体验

## 四、已知缺陷活体复现（改造叙事第一份实证）

下单后几分钟：`order.status` 1→5（延迟消息自动关单，RabbitMQ 延迟插件真实触发），
**但 stock 仍是 498（未恢复）**——缺陷清单第 2 条"取消订单不恢复库存"在真实链路上复现。
后续"Agent 并发调用打穿业务面"的改造每一条都有了对照基线。

## 考点（自己回答）

- MallClient 的 401 重试为什么"恰好一次"而不是无限重试？（提示：吊销竞态 vs 密码错误，后者重试无意义还会打死网关）
- 为什么把 tool 事件改从 ai 块的 tool_calls 发出，而不是用 ToolMessage？（提示：时序——用户要在工具执行前看到"正在调用"；以及参数在调用轮才有）
- 延迟消息自动关单的 TTL 是谁定的？去哪改？（提示：trade-service 的下单代码里，搜 delayed）
