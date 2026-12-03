"""注册表单例入口。"""
from functools import lru_cache

from app.agents.registry import Registry, RegistryError

__all__ = ["Registry", "RegistryError", "get_registry"]


@lru_cache
def get_registry() -> Registry:
    from app.config import get_settings
    return Registry(agents_dir=get_settings().agents_dir)
