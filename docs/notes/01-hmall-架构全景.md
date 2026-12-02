# 成长笔记 01：hmall 架构全景（从零理解一个微服务项目）

> 阅读原则：每个组件都问"没有它会出什么事"。记组件名没用，记住问题。

## 1. 项目是什么

一个电商商城的微服务版：用户注册登录 → 浏览/搜索商品 → 加购物车 → 下单 → 支付 → 超时未付自动取消。业务烂大街，但它的**微服务骨架**是标准生产形态，我们二创的底座就是它。

## 2. 一次请求的完整旅程（先建立整体感）

```
浏览器
 → nginx (18080, 静态页 + /api 反代)     ← 只是个转发员
 → hm-gateway (15280)                     ← 统一大门：验 JWT、改写路由
 → item-service (8081)                   ← 业务处理
 → MySQL 的 hm-item 库                     ← 数据落地
```

## 3. 九个模块 = 三种角色

| 角色 | 模块 | 说明 |
|---|---|---|
| **库**（被别人 import，自己不能跑） | hm-common | 工具箱：异常体系、UserContext(ThreadLocal)、分页对象、统一返回 R |
| | hm-api | **跨服务调用的"合同"**：Feign 接口 + DTO |
| **程序**（有启动类，独立进程） | hm-gateway | 流量统一入口 |
| | user / cart / item / trade / pay-service | 5 个业务服务 |
| 遗留 | hm-service | 教程早期的单体版（阶段0不碰） |

判断方法：有没有 `XxxApplication.java`（启动类）。

## 4. 中间件逐个讲：没有它会怎样

### 4.1 Nacos（注册中心 + 配置中心）

**没有注册中心会怎样**：trade 要调 item 的接口，就得在配置里写死 `http://192.168.x.x:8083`。item 一重启换端口/换机器/IP 变了，所有调用方全崩；想加第二台 item 做负载均衡？没门。

**有了它**：每个服务启动时把自己的"名字+IP+端口"注册进 Nacos；调用方按**服务名**要地址列表，自己挑一个（负载均衡）。服务挂了自动摘除。

**配置中心的另一半**：`bootstrap.yaml` 里的 shared-jdbc/mq/seata 等共享配置存在 Nacos 上——改一次数据库地址，所有服务生效，不用挨个改配置重新打包。

### 4.2 hm-gateway（网关）

**没有网关会怎样**：每个服务都得暴露给外网；鉴权代码每个服务写一遍；前端得记住 5 个服务的地址。

**有了它**：一个统一入口做三件事——路由转发（`/items/**` → item-service）、统一鉴权（AuthGlobalFilter 验 JWT）、横切逻辑（限流、日志以后都在这加）。**这个思想我们阶段1自研 SSE 网关时会再用一次**。

### 4.3 OpenFeign + hm-api（服务间调用）

**没有它会怎样**：服务间调用得手写 HTTP（拼 URL、序列化、处理响应码）。hmall 里恰好留着活教材——`cart-service/CartServiceImpl.java:94-114` 有段被注释的 RestTemplate 代码，十几行干的事，Feign 一行接口声明搞定：

```java
// hm-api 里的"合同"——只定义，不实现
@FeignClient("item-service")
public interface ItemClient {
    @GetMapping("/items")
    List<ItemDTO> queryItemsByIds(@RequestParam("ids") Collection<Long> ids);
}
// 调用方直接当本地方法用，底层自动变 HTTP
List<ItemDTO> items = itemClient.queryItemsByIds(itemIds);
```

**为什么 hm-api 要独立成模块（上一节的思考题答案）**：
1. **契约共享**：trade、pay、cart 都要调 item，合同写一份，三家引用同一个 jar——改接口时所有消费方编译期就报错，而不是运行时才炸；
2. **生产者不需要它**：item-service 实现的是 HTTP 接口，不需要引 Feign 客户端定义——依赖方向干净；
3. **解耦**：接口定义和实现物理分离，消费方只依赖抽象。

底层原理：Feign 给接口生成**动态代理**，调用方法时 → 读注解拼 HTTP 请求 → 发出 → 把 JSON 反序列化成返回类型。你感觉在调本地方法，实际跨了网络。

### 4.4 Seata（分布式事务）

**没有它会怎样**：下单要动三个库——trade 写订单、item 扣库存、cart 删购物车记录。三个库各自提交本地事务。如果扣库存失败但订单已落库 → **脏订单**（用户看到订单，实际没库存）。

**有了它**：`@GlobalTransactional` 包住整个下单方法，Seata 协调各分支：全成功才真正提交，任一失败用 **undo_log 表里的反向 SQL 自动补偿**（这正是阶段0计划里我们每库建 undo_log 表的原因——现在对上了）。

### 4.5 RabbitMQ（消息队列）

**没有它会怎样**：两个具体场景——
1. **订单超时取消**：不用 MQ 就得定时任务扫全表（`status=1 AND create_time < now-10min`），表大了就是灾难；
2. **支付成功通知**：pay 改完状态后直接 HTTP 调 trade，trade 挂了支付就"成功但订单还是待付款"。

**有了它**：
1. 下单时发一条**延迟消息**（10 秒后投递），到期消费者查支付状态，没付就取消——精确、无扫描；
2. pay 发 `pay.success` 消息就返回，trade 消费者慢慢处理——**异步解耦**，trade 短暂挂掉消息也不丢（排队等它活过来）。

### 4.6 Redis（诚实盘点：教程里是坑位）

item-service 引了依赖但**代码里基本没用**——这是教程留下的半成品。它的真实用途是热点数据缓存（商品详情 QPS 高，不能每次打 MySQL）。**阶段 2 压测打挂商品接口时，它才真正登场**——这正是"压测驱动迭代"的第一现场。

### 4.7 同样诚实盘点：ES 半成品、Sentinel 只有 cart 接

- Elasticsearch：只有测试类，没有搜索接口和数据同步（阶段3再决定要不要）；
- Sentinel（限流熔断）：只有 cart-service 引了依赖。阶段 2 我们会全服务接上——理由同样由压测给出。

## 5. 最值得背下来的一条链路：用户身份透传（面试高频）

**问题**：用户登录后，他的请求穿过网关、进入 item-service、再被 item 服务通过 Feign 调到下游——**业务代码怎么知道"当前用户是谁"？** 难道每层方法都加个 userId 参数？（侵入性太大）

**hmall 的解法（四段接力，每段一个文件）**：

```
① 登录时 user-service 用 JWT 签发 token（含 userId）给浏览器
② 网关 AuthGlobalFilter.java：验签 → 把 userId 塞进请求头 "user-info" 转发
③ 每个服务 UserInfoInterceptor.java：读 header → 存进 ThreadLocal（UserContext）
   → 业务代码任何位置 UserContext.getUser() 直接拿，不用传参
④ Feign 拦截器 DefaultFeignConfig.java：调下游前从 ThreadLocal 取出 → 再塞进下游的 header
   → 接力传给下一个服务
```

**埋个钩子**：ThreadLocal 绑定的是"当前处理请求的线程"。MQ 消费者线程、异步线程里它是**空的**——这正是你启明星辰做 Redis 收件箱回传时处理过的问题域。阶段 2 压测/异步化时我们会亲手撞见它。

## 6. 三条业务链路（串一遍即可，细节到阶段1再深入）

1. **下单**（`trade/OrderServiceImpl.createOrder`）：Seata 全局事务 → Feign 查商品 → 写订单+明细 → Feign 清购物车 → Feign 扣库存 → 发延迟消息
2. **超时取消**（`OrderDelayMessageListener`）：收到 10s 后的延迟消息 → 查支付流水 → 已付补状态 / 未付取消订单（**教程没做恢复库存——我们的改造点 #2**）
3. **支付**（`pay/PayOrderServiceImpl`）：幂等校验（防重复下单支付单）→ Feign 扣余额 → 乐观锁改支付单状态 → MQ 通知 trade

## 7. 数据库为什么拆 5 个库

user/cart/item/trade/pay 各一个库——**database-per-service 模式**：服务间不共享表，只能通过 API 访问彼此数据。换来的是：耦合隔离（改表结构不炸别人）、独立扩容（交易库压力大单独加机器）、故障隔离。代价就是 4.4 的分布式事务问题——**架构没有银弹，只有权衡**，这句话面试可以原样说。

## 8. 自测清单（能脱稿答出 = 这节课过关）

1. 为什么需要网关而不是让前端直连各服务？
2. hm-api 为什么独立成模块？
3. Feign 调用 `itemClient.queryItemsByIds()` 时底层发生了什么？
4. 订单超时取消为什么用延迟消息而不是定时扫表？
5. Seata 解决什么问题？undo_log 表是干嘛的？
6. 用户身份透传链路中，为什么用 header + ThreadLocal 而不是层层传参？
7. Redis/ES/Sentinel 在这个项目里为什么说是"坑位"？我们什么时候补、怎么决定先后？

## 我的理解（自己填，填不出=没懂，回去问）

-
-
-
