"""可观测横切（观察者模式）：Langfuse 埋点，可插拔——没配 key 则静默关闭。

设计要点（docs/notes/03）：
- 挂在 LangChain callbacks 机制上，业务代码零侵入；
- langfuse SDK v3+ 从环境变量读密钥（构造器只收 public_key），
  这里把 Settings 的值注入进程环境后再构造 handler。
"""
import os
from functools import lru_cache

from app.config import get_settings


@lru_cache
def get_callbacks():
    settings = get_settings()
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return None

    os.environ["LANGFUSE_PUBLIC_KEY"] = settings.langfuse_public_key
    os.environ["LANGFUSE_SECRET_KEY"] = settings.langfuse_secret_key
    os.environ["LANGFUSE_HOST"] = settings.langfuse_host

    from langfuse.langchain import CallbackHandler

    # 空参构造：走 SDK 全局客户端（从环境变量初始化）。
    # 传 public_key 会去找"已注册的同 key 客户端"导致 Skipping tracing。
    return [CallbackHandler()]
