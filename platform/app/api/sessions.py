"""会话 REST API：资源化四动作（未来 CLI/skill 的一一映射面）。

薄路由铁律：参数解析 -> 调 app.sessions 服务层 -> 异常翻译（SessionNotFound→404）。
GET /api/sessions?agent=&page=&size=  列表（updated_at 倒序）
GET /api/sessions/{id}               详情（含全部消息：user/assistant/tool）
PATCH /api/sessions/{id}             重命名（部分更新语义）
DELETE /api/sessions/{id}            删除（级联消息）
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app import sessions as store
from app.models import MessageRow

router = APIRouter()


class RenameIn(BaseModel):
    title: str


@router.get("/api/sessions")
async def list_sessions(agent: str = Query(""), page: int = Query(1, ge=1),
                        size: int = Query(20, ge=1, le=100)):
    rows, total = await store.list_sessions(agent=agent, page=page, size=size)
    return {"total": total, "items": [
        {"id": r.id, "agent": r.agent, "title": r.title,
         "created_at": r.created_at.isoformat() if r.created_at else None,
         "updated_at": r.updated_at.isoformat() if r.updated_at else None}
        for r in rows]}


@router.get("/api/sessions/{sid}")
async def get_session_detail(sid: str):
    row = await store.get_session(sid)
    if row is None:
        raise HTTPException(404, f"会话不存在: {sid}")
    msgs = await store.list_messages(sid)
    return {"id": row.id, "agent": row.agent, "title": row.title,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "updated_at": row.updated_at.isoformat() if row.updated_at else None,
            "messages": msgs}


@router.patch("/api/sessions/{sid}", status_code=204)
async def rename_session(sid: str, body: RenameIn):
    try:
        await store.rename_session(sid, body.title)
    except store.SessionNotFound as e:
        raise HTTPException(404, str(e))


@router.delete("/api/sessions/{sid}", status_code=204)
async def delete_session(sid: str):
    try:
        await store.delete_session(sid)
    except store.SessionNotFound as e:
        raise HTTPException(404, str(e))
