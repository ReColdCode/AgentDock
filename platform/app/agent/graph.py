"""LangChain v1 运行时适配器：按注册包 spec 构建 Agent。

runtime 原则（spec 4.x）：平台不绑定框架——本文件只是 RUNTIMES 表中的一个适配器；
手搓 loop / 其他 Agent SDK 实现同样的构建签名即可接入 registry。
模型接入仍走 config（阶段1切 LiteLLM 只改配置）。
"""
from typing import Any

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from app.config import get_settings
from app.tools.catalog import TOOL_CATALOG


def build_langchain_agent(spec: dict[str, Any]):
    settings = get_settings()
    model_cfg = spec.get("model") or {}
    model = init_chat_model(
        model_cfg.get("name", settings.llm_model_name),
        model_provider=model_cfg.get("provider", settings.llm_provider),
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        temperature=model_cfg.get("temperature", 0.2),
    )
    tools = [
        TOOL_CATALOG[name]["tool"]
        for name in (spec.get("tools") or {}).get("allow", [])
    ]
    return create_agent(model, tools=tools, system_prompt=spec["system_prompt"])
