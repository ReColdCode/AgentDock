"""ORM 模型单测：sqlite 内存库建表 + 基本读写（可移植性同时被验证）。"""
import pytest
import pytest_asyncio
from sqlalchemy import select

from app.db import _set_engine, init_models


# pytest-asyncio 严格模式：async fixture 必须用 pytest_asyncio.fixture
@pytest_asyncio.fixture(autouse=True)
async def _mem_db():
    eng = _set_engine("sqlite+aiosqlite:///:memory:")
    await init_models(eng)
    yield eng


@pytest.mark.asyncio
async def test_session_roundtrip():
    from app.db import get_session
    from app.models import SessionRow
    async with get_session() as s:
        s.add(SessionRow(id="s1", agent="mall-user", title="你好"))
        await s.commit()
        row = (await s.execute(
            select(SessionRow).where(SessionRow.id == "s1"))).scalar_one()
        assert row.agent == "mall-user"
        assert row.created_at is not None, "时间戳默认值必须由数据库生成"


@pytest.mark.asyncio
async def test_message_ordering_and_tool_fields():
    from app.db import get_session
    from app.models import MessageRow
    async with get_session() as s:
        s.add_all([
            MessageRow(session_id="s1", role="user", content="第一句"),
            MessageRow(session_id="s1", role="assistant", content="回答"),
            MessageRow(session_id="s1", role="tool", content="",
                       tool_name="cart.list", tool_args={"x": 1}),
        ])
        await s.commit()
        rows = (await s.execute(
            select(MessageRow).where(MessageRow.session_id == "s1")
            .order_by(MessageRow.id))).scalars().all()
        assert [r.role for r in rows] == ["user", "assistant", "tool"], "自增 id 保证插入序"
        assert rows[2].tool_name == "cart.list"
        assert rows[2].tool_args == {"x": 1}, "JSON 列在 sqlite 上也要可用（可移植）"
