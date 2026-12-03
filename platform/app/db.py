"""平台存储引擎（SQLAlchemy 2.0 async）。

设计（P1 决策①，2026-12-03 用户拍板）：agentdock 库为会话唯一真相源，
不用 langgraph checkpointer、不用 Redis——分页查询/评测/CLI 化都要求
会话是规整表资产（checkpointer 的 blob 是私有格式，谁也读不了）。
测试经 _set_engine 注入 sqlite 内存库：模型层禁用 MySQL 专有类型保证可移植。
"""
from functools import lru_cache

from sqlalchemy.ext.asyncio import (AsyncEngine, AsyncSession,
                                    async_sessionmaker, create_async_engine)

from app.config import settings

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker | None = None


def _set_engine(url: str, **engine_kwargs) -> AsyncEngine:
    """测试注入专用（可传 poolclass 等）；生产路径走 get_engine()。"""
    global _engine, _session_factory
    _engine = create_async_engine(url, echo=False, **engine_kwargs)
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


@lru_cache
def _prod_engine() -> AsyncEngine:
    if not settings.db_url:
        raise RuntimeError("db_url 未配置（.env 的 PLATFORM_DB_URL），fail-closed")
    return create_async_engine(settings.db_url, echo=False, pool_pre_ping=True)


def get_engine() -> AsyncEngine:
    return _engine if _engine is not None else _prod_engine()


def get_session() -> AsyncSession:
    """同步调用、异步上下文：async with get_session() as s: ...
    （async_sessionmaker() 是同步工厂，返回的 AsyncSession 才是 async CM——
    这里若写成 async def 会返回 coroutine，调用方 async with 直接炸）"""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory()


async def init_models(engine: AsyncEngine) -> None:
    """create_all：表结构还在快速演化期，P4 稳定后再引入 Alembic 迁移。"""
    from app.models import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
