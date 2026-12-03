"""api 层单测：FakeAgent 注入假事件流，验证 SSE 三事件协议（不依赖真实 LLM）。"""
from fastapi.testclient import TestClient


class _Chunk:
    def __init__(self, content):
        self.content = content


class FakeAgent:
    """模拟 build_agent() 的产物：只吐出我们关心的事件序列。"""

    def __init__(self):
        self.called_with = None

    async def astream_events(self, inputs, config=None, version="v2"):
        self.called_with = inputs
        yield {"event": "on_tool_start", "name": "item.search",
               "data": {"input": {"keyword": "耳机"}}}
        yield {"event": "on_chat_model_stream", "data": {"chunk": _Chunk("为您找到")}}
        yield {"event": "on_chat_model_stream", "data": {"chunk": _Chunk("4款耳机")}}
        # Anthropic 形态：content 为内容块列表
        yield {"event": "on_chat_model_stream",
               "data": {"chunk": _Chunk([{"type": "text", "text": "，最便宜159元"}])}}
        yield {"event": "on_chain_stream", "data": {"chunk": "应被忽略的事件"}}


def test_chat_sse_protocol(monkeypatch):
    from app.main import app
    from app.api import chat as chatmod

    fake = FakeAgent()
    monkeypatch.setattr(chatmod, "build_agent", lambda name=None: fake)
    monkeypatch.setattr(chatmod, "get_callbacks", lambda: None)

    client = TestClient(app)
    with client.stream("POST", "/api/chat", json={"message": "有哪些耳机"}) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        body = "".join(chunk.decode() for chunk in resp.iter_raw())

    # 三事件协议逐项验证
    assert '"tool": "item.search"' in body, "工具事件必须出现在流中（评测轨迹数据源）"
    assert "为您找到" in body and "4款耳机" in body, "delta 事件应按序输出"
    assert "最便宜159元" in body, "Anthropic 内容块列表形态的文本必须被提取"
    assert '"done": true' in body, "必须有终界事件"
    assert "应被忽略的事件" not in body, "无关事件类型不得泄漏到 SSE"
    assert fake.called_with is not None, "用户消息必须传入 agent"
