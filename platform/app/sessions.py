"""会话服务层：平台库上的 repository（chat 与 REST API 共用）。

API 资源化约束（spec 执行原则 7）：本层函数即未来 CLI/skill 的动作面，
命名保持资源语义（create/get/list/rename/delete/append/load_history）。
"""
import uuid

from sqlalchemy import delete, func, select, update

# 注意别名：本文件自己有个服务层 get_session(sid)，与 db 层的会话工厂重名——
# 不别名的话，后定义的模块级函数会把 import 遮蔽掉（自遮蔽坑）
from app.db import get_session as _db_session

from app.models import MessageRow, SessionRow


class SessionNotFound(LookupError):
    pass


async def create_session(agent: str, first_message: str) -> SessionRow:
    row = SessionRow(id=uuid.uuid4().hex, agent=agent,
                     title=(first_message or "").strip()[:20] or "新会话")
    async with _db_session() as s:
        s.add(row)
        await s.commit()
        # commit 后默认 expire——refresh 拿数据库生成的 created_at 等字段
        await s.refresh(row)
    return row


async def get_session(sid: str) -> SessionRow | None:
    async with _db_session() as s:
        return (await s.execute(
            select(SessionRow).where(SessionRow.id == sid))).scalar_one_or_none()


async def list_sessions(agent: str = "", page: int = 1, size: int = 20
                        ) -> tuple[list[SessionRow], int]:
    """updated_at 倒序（最近活跃在前）；size 上限 100 防滥用。"""
    async with _db_session() as s:
        base = select(SessionRow)
        if agent:
            base = base.where(SessionRow.agent == agent)
        total = (await s.execute(
            select(func.count()).select_from(base.subquery()))).scalar_one()
        rows = (await s.execute(
            base.order_by(SessionRow.updated_at.desc(), SessionRow.id)
            .offset((max(page, 1) - 1) * size).limit(min(size, 100)))
        ).scalars().all()
        return list(rows), total


async def rename_session(sid: str, title: str) -> None:
    async with _db_session() as s:
        r = await s.execute(update(SessionRow).where(SessionRow.id == sid)
                            .values(title=title.strip()[:128]))
        await s.commit()
        if r.rowcount == 0:
            raise SessionNotFound(sid)


async def delete_session(sid: str) -> None:
    """硬删 + 级联：P1 会话不是审计对象，评测留档归评测资产自己（职责不混淆）。"""
    async with _db_session() as s:
        await s.execute(delete(MessageRow).where(MessageRow.session_id == sid))
        r = await s.execute(delete(SessionRow).where(SessionRow.id == sid))
        await s.commit()
        if r.rowcount == 0:
            raise SessionNotFound(sid)


async def append_messages(sid: str, rows: list[MessageRow]) -> None:
    if not rows:
        return
    async with _db_session() as s:
        s.add_all(rows)
        # 坑：模型的 onupdate 只对该行被 UPDATE 时生效，往 messages 插行
        # 不会触碰 sessions 行——列表按活跃排序必须显式 bump
        await s.execute(update(SessionRow).where(SessionRow.id == sid)
                        .values(updated_at=func.now()))
        await s.commit()


async def list_messages(sid: str) -> list[dict]:
    """会话全部消息（含 tool 明细，按时间线）——详情页/评测数据源。"""
    async with _db_session() as s:
        rows = (await s.execute(
            select(MessageRow).where(MessageRow.session_id == sid)
            .order_by(MessageRow.id))).scalars().all()
    return [{"role": r.role, "content": r.content, "tool_name": r.tool_name,
             "tool_args": r.tool_args,
             "created_at": r.created_at.isoformat() if r.created_at else None}
            for r in rows]


async def load_history(sid: str, limit: int = 20) -> list[tuple[str, str]]:
    """只回放 user/assistant 文本对，最近 limit 条（上下文预算，P3 再调）。

    取最近 N 条必须 ORDER BY id DESC LIMIT n 再 reversed 恢复时间线；
    ORDER BY id ASC LIMIT n 取到的是最早 N 条，正好反。
    """
    async with _db_session() as s:
        rows = (await s.execute(
            select(MessageRow.role, MessageRow.content)
            .where(MessageRow.session_id == sid,
                   MessageRow.role.in_(["user", "assistant"]),
                   MessageRow.content != "")
            .order_by(MessageRow.id.desc()).limit(limit))).all()
    return [(role, content) for role, content in reversed(rows)]
