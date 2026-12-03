# 06 · 控制台布局错乱排障——CSS 移植时被忽略的一层 DOM

> 2026-12-03 · 控制台上线当天被用户抓包："你自己打开看一看，完全错乱了"。
> 这是本项目第一个**交付前没自己看渲染效果**导致的返工，值得记一辈子。

## 症状（无头 Chrome 截图 + 视觉模型描述）

- 侧边栏只在左上角占 220px 宽、内容多高它就多高（约 380px），下面全是空的
- 主内容区从侧边栏**底部**开始排——两者纵向堆叠
- 主区宽度塌缩到内容宽度（对话卡片只有 ~335px），右侧半屏空白

## 根因：一层没写进 CSS 的 DOM

v3 原型（纯 HTML）里，`body` 自己就是 flex 容器：

```html
<body>              <!-- display:flex -->
  <aside class="sidebar">  <!-- flex 子项 -->
  <div class="main">      <!-- flex:1 -->
</body>
```

React 版多了一层挂载容器 `#root`，真实 DOM 变成：

```html
<body>              <!-- 依然是 display:flex -->
  <div id="root">   <!-- 但它只是普通块级元素！ -->
    <aside class="sidebar">
    <div class="main">
```

CSS 移植时只给了 `#root { height:100% }`，忘了把 flex 容器的角色**移交**给它。于是：

1. `#root` 是块级容器 → sidebar / main 按普通文档流**纵向堆叠**
2. `.main { flex:1 }` 在非 flex 父容器里是废规则 → 宽度塌缩
3. sidebar 失去 flex 拉伸 → 高度只剩内容高度

三种症状，一个根因。修复一行：

```css
#root { display: flex; width: 100%; }
```

## 方法论收获

1. **CSS 是按 DOM 结构写的，移植 CSS 必须核对 DOM 结构是否一致**——框架往 DOM 里插的每一层（挂载容器、Provider、Fragment）都可能让选择器语义悄悄变化。
2. **flex 布局的三个失败信号**：子项纵向堆叠（父不是 flex）、宽度/高度塌缩（flex:1 失效）、子项不拉伸（失去 align-items:stretch）——看到它们先查最近的 flex 祖先。
3. **前端交付前必须无头截图自检**。本次排障全程 20 分钟，其中"拍截图→视觉模型描述→对照源码"的闭环很快；错在交付时跳过了这一步。已固化为流程：`build → 本地 preview → 无头截图 → 部署 → 服务器截图复验`。

## 考点（自己回答）

- 为什么 `body` 的 `display:flex` "传不下去"？——flex 是**容器自身**的属性，只影响直接子项，不继承。
- 如果不用给 `#root` 加 flex，还有什么修法？——把 `.sidebar` 和 `.main` 的布局规则改成 `#root { display:grid; grid-template-columns: 220px 1fr }`，或在 App 组件里直接把 className 挂到条件容器上；但"移交 flex 容器角色"改动最小、语义最清晰。
