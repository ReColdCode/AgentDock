"""平台元信息 API：工具目录 / 平台状态（控制台数据源）。

铁律：status 响应不得包含任何密钥材料。
"""
from fastapi import APIRouter

from app.config import get_settings
from app.tools.catalog import TOOL_CATALOG

router = APIRouter()


@router.get("/api/tools")
def list_tools() -> list[dict]:
    return [
        {"name": name, "risk": meta["risk"], "domain": meta["domain"]}
        for name, meta in TOOL_CATALOG.items()
    ]


@router.get("/api/platform/status")
def platform_status() -> dict:
    settings = get_settings()
    from app.agents import get_registry

    return {
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model_name,
        "gateway": settings.llm_base_url,
        "gateway_is_litellm": "14000" in settings.llm_base_url,
        "langfuse_enabled": bool(settings.langfuse_public_key and settings.langfuse_secret_key),
        "agents": get_registry().list_names(),
    }
