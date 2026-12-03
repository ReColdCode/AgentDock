"""共享 fixture：API 层测试用的文件版 sqlite 库。

为什么不用 :memory:：TestClient 在独立线程的事件循环里跑 app，
StaticPool 共享的单条 aiosqlite 连接会跨事件循环使用而报错；
NullPool + 文件库 = 每次取连接都新开（连接只属于一个循环），数据在文件里共享。
"""
import pytest_asyncio
from sqlalchemy.pool import NullPool

from app.db import _set_engine, init_models


@pytest_asyncio.fixture
async def file_db(tmp_path):
    eng = _set_engine(f"sqlite+aiosqlite:///{tmp_path / 'p1.db'}",
                      poolclass=NullPool)
    await init_models(eng)
    yield eng
