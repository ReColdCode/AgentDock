"""会话 REST API 单测：资源化四动作（list/get/rename/delete）。"""
import pytest
import pytest_asyncio
from fastapi.testclient import TestClient

from app.models import MessageRow


@pytest_asyncio.fixture(autouse=True)
async def _db(file_db):
    yield


@pytest.fixture
def client():
    from app.main import app
    return TestClient(app)


async def _seed_one():
    """造一个带三类消息的会话，返回 (sid, title)。"""
    from app.sessions import append_messages, create_session
    row = await create_session("mall-user", "看看键盘")
    await append_messages(row.id, [
        MessageRow(session_id=row.id, role="user", content="看看键盘"),
        MessageRow(session_id=row.id, role="tool", content="",
                   tool_name="item.search", tool_args={"keyword": "键盘"}),
        MessageRow(session_id=row.id, role="assistant", content="找到2款"),
    ])
    return row.id, row.title


@pytest.mark.asyncio
async def test_list_shape_and_total(client):
    sid, _ = await _seed_one()
    r = client.get("/api/sessions")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1 and len(body["items"]) == 1
    item = body["items"][0]
    assert set(item) >= {"id", "agent", "title", "updated_at"}, "列表项字段契约"
    assert item["id"] == sid and item["agent"] == "mall-user"


@pytest.mark.asyncio
async def test_list_agent_filter(client):
    await _seed_one()
    r = client.get("/api/sessions", params={"agent": "mall-ops"})
    assert r.json()["total"] == 0, "agent 过滤生效"


@pytest.mark.asyncio
async def test_detail_contains_tool_rows(client):
    sid, _ = await _seed_one()
    r = client.get(f"/api/sessions/{sid}")
    assert r.status_code == 200
    d = r.json()
    assert d["id"] == sid and len(d["messages"]) == 3
    tool = next(m for m in d["messages"] if m["role"] == "tool")
    assert tool["tool_name"] == "item.search" and tool["tool_args"] == {"keyword": "键盘"}, \
        "工具明细必须完整返回（会话详情页/评测数据源）"


@pytest.mark.asyncio
async def test_rename_204_and_missing_404(client):
    sid, _ = await _seed_one()
    assert client.patch(f"/api/sessions/{sid}", json={"title": "新标题"}).status_code == 204
    assert client.patch("/api/sessions/nope", json={"title": "x"}).status_code == 404


@pytest.mark.asyncio
async def test_delete_204_then_detail_404(client):
    sid, _ = await _seed_one()
    assert client.delete(f"/api/sessions/{sid}").status_code == 204
    assert client.get(f"/api/sessions/{sid}").status_code == 404
