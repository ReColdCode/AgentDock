"""可观测横切（观察者模式）：Langfuse 埋点，可插拔——没配 key 则静默关闭。

设计要点（docs/notes/03）：
- 挂在 LangChain callbacks 机制上，业务代码零侵入；
- 阶段 6 部署 Langfuse 后填 key 即生效，代码不变。
"""
from functools import lru_cache

from app.config import get_settings


@lru_cache
def get_callbacks():
    settings = get_settings()
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return None
    from langfuse.langchain import CallbackHandler

    return [CallbackHandler(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )]
