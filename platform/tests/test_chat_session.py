"""chat 会话化单测：session 事件/历史装配/落库/并发串行/错误码（FakeAgent+文件sqlite）。"""
import asyncio
import json
import threading

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient


class _Msg:
    def __init__(self, type, content="", tool_calls=None):
        self.type = type
        self.content = content
        self.tool_calls = tool_calls


class FakeAgent:
    def __init__(self, delay=0.0):
        self.delay = delay
        self.inputs = []
        self.events = []  # 串行测试用：记录 enter/exit 顺序

    async def astream(self, inputs, config=None, stream_mode=None):
        self.inputs.append(inputs)
        self.events.append("enter")
        try:
            if self.delay:
                await asyncio.sleep(self.delay)
            yield _Msg("ai", "", tool_calls=[
                {"name": "cart.list", "args": {}, "id": "c1"}]), {}
            yield _Msg("ai", "第一轮回答"), {}
        finally:
            self.events.append("exit")


@pytest_asyncio.fixture(autouse=True)
async def _db(file_db):
    yield


def _setup(monkeypatch, fake):
    from app.main import app
    from app.api import chat as chatmod
    monkeypatch.setattr(chatmod, "build_agent", lambda name=None: fake)
    monkeypatch.setattr(chatmod, "get_callbacks", lambda: None)
    return TestClient(app)


def _post(client, body):
    with client.stream("POST", "/api/chat", json=body) as resp:
        assert resp.status_code == 200
        return "".join(c.decode() for c in resp.iter_raw())


def _sid_of(body: str) -> str:
    line = next(l for l in body.splitlines() if '"session"' in l)
    return json.loads(line[6:])["session"]


@pytest.mark.asyncio
async def test_first_message_creates_session_and_persists(monkeypatch):
    client = _setup(monkeypatch, FakeAgent())
    body = _post(client, {"message": "你好", "agent": "mall-user"})

    assert '"session"' in body and '"agent": "mall-user"' in body, "首事件必须携带 session 与 agent"
    sid = _sid_of(body)

    from app.sessions import get_session, load_history
    row = await get_session(sid)
    assert row is not None and row.title == "你好"
    hist = await load_history(sid)
    assert hist == [("user", "你好"), ("assistant", "第一轮回答")], "用户+助手消息都落库"


@pytest.mark.asyncio
async def test_tool_rows_persisted_but_not_replayed(monkeypatch):
    client = _setup(monkeypatch, FakeAgent())
    sid = _sid_of(_post(client, {"message": "查购物车", "agent": "mall-user"}))

    from sqlalchemy import select
    from app.db import get_session as db_session
    from app.models import MessageRow
    from app.sessions import load_history
    async with db_session() as s:
        tools = (await s.execute(
            select(MessageRow).where(MessageRow.session_id == sid,
                                     MessageRow.role == "tool"))).scalars().all()
    assert len(tools) == 1 and tools[0].tool_name == "cart.list"
    assert tools[0].tool_args == {}, "工具调用参数应结构化落库"
    assert load_history is not None and all(
        r != "tool" for r, _ in await load_history(sid)), "工具行不进回放历史"


@pytest.mark.asyncio
async def test_second_message_carries_history(monkeypatch):
    fake = FakeAgent()
    client = _setup(monkeypatch, fake)
    sid = _sid_of(_post(client, {"message": "第一句", "agent": "mall-user"}))
    _post(client, {"message": "第二句", "agent": "mall-user", "session_id": sid})

    msgs = str(fake.inputs[1]["messages"])
    assert "第一句" in msgs and "第一轮回答" in msgs, "第二轮必须带上第一轮历史"


@pytest.mark.asyncio
async def test_same_session_serialized(monkeypatch, file_db):
    """并发串行性直测：同一事件循环上并发跑两个 _sse 生成器。

    不走 TestClient 多线程：httpx Client 非线程安全 + 每请求独立事件循环，
    asyncio.Lock 跨循环等待行为未定义（实测挂死）——锁的串行属性在单循环上
    直接验证即可，路由层 404/422 另有测试覆盖。
    """
    fake = FakeAgent(delay=0.1)
    monkeypatch.setattr("app.api.chat.build_agent", lambda name=None: fake)
    monkeypatch.setattr("app.api.chat.get_callbacks", lambda: None)

    from app import sessions as store
    from app.api.chat import _sse
    row = await store.create_session("mall-user", "开场")

    async def drain(msg: str) -> list[str]:
        return [chunk async for chunk in _sse(msg, "mall-user", row.id)]

    await asyncio.gather(drain("并发0"), drain("并发1"))

    assert fake.events == ["enter", "exit", "enter", "exit"], \
        "同一会话的两条消息必须严格串行（后到者等锁），不能交错"
    hist = await store.load_history(row.id)
    contents = [c for _, c in hist]
    # create_session 只建会话行不写消息——历史从第一条真实消息开始
    assert contents == ["并发0", "第一轮回答", "并发1", "第一轮回答"], \
        "两轮完整落库且时间线严格不交错（串行语义的直接证据）"


@pytest.mark.asyncio
async def test_partial_persisted_on_disconnect(monkeypatch, file_db):
    """客户端中途断开：已累积的半截回答也必须落库（半截优于丢失）。"""
    fake = FakeAgent(delay=0.05)
    monkeypatch.setattr("app.api.chat.build_agent", lambda name=None: fake)
    monkeypatch.setattr("app.api.chat.get_callbacks", lambda: None)

    from app import sessions as store
    from app.api.chat import _sse
    row = await store.create_session("mall-user", "断开测试")

    gen = _sse("断开测试问题", "mall-user", row.id)
    it = gen.__aiter__()
    await it.__anext__()          # session 事件
    await it.__anext__()          # tool 事件
    await it.__anext__()          # 第一个 delta（已有半截文本再断开）
    await gen.aclose()            # 客户端断开 → 生成器被关闭

    hist = await store.load_history(row.id)
    roles = [r for r, _ in hist]
    assert roles == ["user", "assistant"], "半截回答也要落库"
    tool_rows = [m for m in await store.list_messages(row.id) if m["role"] == "tool"]
    assert len(tool_rows) == 1, "断开前已发生的工具调用明细必须保留"


def test_unknown_session_404(monkeypatch):
    client = _setup(monkeypatch, FakeAgent())
    with client.stream("POST", "/api/chat",
                       json={"message": "x", "agent": "mall-user",
                             "session_id": "nope"}) as resp:
        assert resp.status_code == 404


def test_agent_mismatch_422(monkeypatch):
    client = _setup(monkeypatch, FakeAgent())
    sid = _sid_of(_post(client, {"message": "a", "agent": "mall-user"}))
    with client.stream("POST", "/api/chat",
                       json={"message": "b", "agent": "mall-ops",
                             "session_id": sid}) as resp:
        assert resp.status_code == 422
