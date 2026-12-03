"""api 层单测：FakeAgent 注入假消息流（messages 模式形状），验证 SSE 协议。"""
import pytest
import pytest_asyncio
from fastapi.testclient import TestClient


@pytest_asyncio.fixture(autouse=True)
async def _db(file_db):
    yield


class _Msg:
    """模拟 messages 模式产出的消息块（ai 轮 / tool 结果）。"""

    def __init__(self, type, content="", tool_calls=None):
        self.type = type
        self.content = content
        self.tool_calls = tool_calls


class FakeAgent:
    """模拟 build_agent() 的产物：astream(stream_mode="messages") 的真实形状。"""

    def __init__(self):
        self.called_with = None
        self.stream_mode = None

    async def astream(self, inputs, config=None, stream_mode=None):
        self.called_with = inputs
        self.stream_mode = stream_mode
        # 第 1 轮：模型决定调工具（content 空，tool_calls 带参数）
        yield _Msg("ai", "", tool_calls=[
            {"name": "item.search", "args": {"keyword": "耳机"}, "id": "c1"},
        ]), {"langgraph_node": "model"}
        # 工具结果块（不应作为 delta 外发）
        yield _Msg("tool", '[{"id":1,"name":"耳机A"}]'), {"langgraph_node": "tools"}
        # 第 2 轮：模型基于工具结果作答（多种 content 形态）
        yield _Msg("ai", "为您找到"), {"langgraph_node": "model"}
        yield _Msg("ai", "4款耳机"), {"langgraph_node": "model"}
        # Anthropic 形态：content 为内容块列表
        yield _Msg("ai", [{"type": "text", "text": "，最便宜159元"}]), {"langgraph_node": "model"}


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
    assert '"keyword": "耳机"' in body, "工具事件应携带调用参数"
    assert "为您找到" in body and "4款耳机" in body, "delta 事件应按序输出"
    assert "最便宜159元" in body, "Anthropic 内容块列表形态的文本必须被提取"
    assert '"done": true' in body, "必须有终界事件"
    assert '[{"id":1' not in body, "工具原始结果不得泄漏为 delta"
    assert fake.called_with is not None, "用户消息必须传入 agent"
    assert fake.stream_mode == "messages", "必须使用 messages 流模式"
