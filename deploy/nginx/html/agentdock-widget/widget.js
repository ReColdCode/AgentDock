/* AgentDock 商城悬浮助手 —— 自包含挂件
 * 注入方式: <link rel="stylesheet" href="/agentdock-widget/widget.css">
 *          <script defer src="/agentdock-widget/widget.js"></script>
 * 通信: POST /agentdock/api/chat (SSE: delta / tool / done)
 */
(function () {
  "use strict";

  var AVATAR = "/agentdock-widget/avatar.png";
  var API = "/agentdock/api/chat";

  var wrap = document.createElement("div");
  wrap.id = "ad-widget";
  wrap.innerHTML =
    '<div class="ad-bubble" title="AI 导购助手" role="button" tabindex="0" aria-label="打开 AI 导购助手">' +
    '<img src="' + AVATAR + '" alt="AI 助手">' +
    '<span class="ad-ping"></span>' +
    '<span class="ad-label">AI 导购助手</span>' +
    "</div>" +
    '<div class="ad-panel" role="dialog" aria-label="AI 导购助手对话面板">' +
    '<div class="ad-head">' +
    '<img src="' + AVATAR + '" alt="">' +
    "<div><b>AI 导购助手</b><small>在线 · 接入真实商城数据</small></div>" +
    '<button class="ad-close" aria-label="收起">✕</button>' +
    "</div>" +
    '<div class="ad-msgs"></div>' +
    '<form class="ad-foot">' +
    '<input placeholder="输入你的问题…" autocomplete="off" aria-label="消息">' +
    '<button type="submit">发送</button>' +
    "</form>" +
    "</div>";
  document.body.appendChild(wrap);

  var bubble = wrap.querySelector(".ad-bubble");
  var panel = wrap.querySelector(".ad-panel");
  var msgs = wrap.querySelector(".ad-msgs");
  var form = wrap.querySelector(".ad-foot");
  var input = wrap.querySelector(".ad-foot input");

  bubble.addEventListener("click", function () {
    panel.classList.toggle("open");
    if (panel.classList.contains("open")) input.focus();
  });
  bubble.addEventListener("keydown", function (e) {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); bubble.click(); }
  });
  wrap.querySelector(".ad-close").addEventListener("click", function () {
    panel.classList.remove("open");
  });

  function scroll() { msgs.scrollTop = msgs.scrollHeight; }
  function add(cls, text) {
    var d = document.createElement("div");
    d.className = "ad-pm " + cls;
    d.textContent = text;
    msgs.appendChild(d);
    scroll();
    return d;
  }

  /* 欢迎语（仅首次打开） */
  var greeted = false;
  bubble.addEventListener("click", function () {
    if (panel.classList.contains("open") && !greeted) {
      greeted = true;
      add("hint", nowLabel());
      add("bot", "你好！我是商城的 AI 导购助手，商品咨询、价格比较都可以问我。\n比如：300 以内有什么蓝牙耳机？");
    }
  });
  function nowLabel() {
    var d = new Date();
    return ("今天 " + d.getHours() + ":" + String(d.getMinutes()).padStart(2, "0"));
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var q = input.value.trim();
    if (!q || form.dataset.busy) return;
    input.value = "";
    add("user", q);
    chat(q);
  });

  function chat(question) {
    form.dataset.busy = "1";
    var typing = document.createElement("div");
    typing.className = "ad-typing";
    typing.innerHTML = "<i></i><i></i><i></i>";
    msgs.appendChild(typing);
    scroll();

    fetch(API, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ message: question }),
    })
      .then(function (resp) {
        if (!resp.ok) throw new Error("HTTP " + resp.status);
        var reader = resp.body.getReader();
        var dec = new TextDecoder();
        var buf = "";
        var bot = null;
        function pump() {
          return reader.read().then(function (r) {
            if (r.done) { finish(); return; }
            buf += dec.decode(r.value, { stream: true });
            var parts = buf.split("\n\n");
            buf = parts.pop();
            parts.forEach(function (p) {
              if (p.indexOf("data:") !== 0) return;
              var ev;
              try { ev = JSON.parse(p.slice(5).trim()); } catch (e) { return; }
              if (ev.tool) {
                var t = document.createElement("div");
                t.className = "ad-tool";
                t.innerHTML = "🔧 <b>" + esc(ev.tool) + "</b> 调用中…";
                msgs.appendChild(t);
                scroll();
              } else if (ev.delta) {
                if (!bot) { typing.remove(); bot = add("bot", ""); }
                bot.textContent += ev.delta;
                scroll();
              } else if (ev.done) {
                finish();
              }
            });
            return pump();
          });
        }
        function finish() {
          typing.remove();
          delete form.dataset.busy;
          if (!bot) add("bot", "（已收到，但没有生成内容）");
          scroll();
        }
        return pump();
      })
      .catch(function (err) {
        typing.remove();
        delete form.dataset.busy;
        var d = document.createElement("div");
        d.className = "ad-err";
        d.textContent = "助手开小差了（" + err.message + "），请稍后再试";
        msgs.appendChild(d);
        scroll();
      });
  }

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
})();
