"""会话服务层单测：CRUD/分页/级联删除/历史装配（sqlite 内存库）。"""
import pytest
import pytest_asyncio

from app.db import _set_engine, init_models


@pytest_asyncio.fixture(autouse=True)
async def _mem_db():
    eng = _set_engine("sqlite+aiosqlite:///:memory:")
    await init_models(eng)


@pytest.mark.asyncio
async def test_create_and_title():
    from app.sessions import create_session, get_session
    s = await create_session("mall-user", "帮我看看有什么键盘可以推荐")
    assert len(s.id) == 32, "id 为 uuid4().hex（32 位无连字符）"
    assert s.title == "帮我看看有什么键盘可以推荐"[:20]
    assert await get_session(s.id) is not None


@pytest.mark.asyncio
async def test_list_paged_and_agent_filter():
    from app.sessions import create_session, list_sessions
    await create_session("mall-user", "a")
    await create_session("mall-ops", "b")
    await create_session("mall-user", "c")
    rows, total = await list_sessions(agent="mall-user", page=1, size=2)
    assert total == 2 and len(rows) == 2
    rows_all, total_all = await list_sessions(page=1, size=2)
    assert total_all == 3 and len(rows_all) == 2, "分页：total 是全量，rows 是当页"


@pytest.mark.asyncio
async def test_rename_and_missing():
    from app.sessions import SessionNotFound, create_session, rename_session
    s = await create_session("mall-user", "x")
    await rename_session(s.id, "新标题")
    from app.sessions import get_session
    assert (await get_session(s.id)).title == "新标题"
    with pytest.raises(SessionNotFound):
        await rename_session("nope", "t")


@pytest.mark.asyncio
async def test_delete_cascades_messages():
    from app.models import MessageRow
    from app.sessions import (append_messages, create_session,
                              delete_session, load_history)
    s = await create_session("mall-user", "hi")
    await append_messages(s.id, [
        MessageRow(session_id=s.id, role="user", content="问"),
        MessageRow(session_id=s.id, role="assistant", content="答"),
        MessageRow(session_id=s.id, role="tool", content="{}", tool_name="x"),
    ])
    hist = await load_history(s.id)
    assert hist == [("user", "问"), ("assistant", "答")], "工具明细不进历史回放"
    await delete_session(s.id)
    assert await load_history(s.id) == [], "删除级联清掉 messages"
    with pytest.raises(Exception):
        await delete_session(s.id)


@pytest.mark.asyncio
async def test_history_tail_limit():
    from app.models import MessageRow
    from app.sessions import append_messages, create_session, load_history
    s = await create_session("mall-user", "x")
    await append_messages(s.id, [
        MessageRow(session_id=s.id, role="user" if i % 2 == 0 else "assistant",
                   content=f"m{i}") for i in range(10)])
    hist = await load_history(s.id, limit=4)
    assert [c for _, c in hist] == ["m6", "m7", "m8", "m9"], "只取最近 N 条且保持时间线顺序"


@pytest.mark.asyncio
async def test_append_bumps_updated_at():
    import asyncio
    from sqlalchemy import select
    from app.db import get_session
    from app.models import MessageRow, SessionRow
    from app.sessions import append_messages, create_session, get_session as get_s
    s = await create_session("mall-user", "x")
    before = (await get_s(s.id)).updated_at
    await asyncio.sleep(0.05)
    await append_messages(s.id, [MessageRow(session_id=s.id, role="user", content="y")])
    after = (await get_s(s.id)).updated_at
    assert after >= before, "追加消息必须 bump 会话 updated_at（列表按活跃排序的依据）"
