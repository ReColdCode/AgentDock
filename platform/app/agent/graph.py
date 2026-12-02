"""Agent 编排层（工厂模式）：全项目唯一的组装点。

api 层永远不直接 new 模型、不碰 LangChain 细节——组装逻辑只在这里。
阶段 1 演进：build_agent() -> build_agent(spec)，按注册包配方生产，签名不变。
"""
from functools import lru_cache

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from app.config import get_settings
from app.tools.items import search_items

SYSTEM_PROMPT = (
    "你是商城的 AI 导购助手，用简洁中文回答。"
    "凡涉及商品、价格、库存的信息，必须先调用搜索工具获取真实数据，严禁编造。"
    "工具返回的价格单位是分，向用户展示时换算为元（例如 19900 分写作 199 元）。"
)


@lru_cache
def build_agent():
    settings = get_settings()
    model = init_chat_model(
        settings.llm_model_name,
        model_provider=settings.llm_provider,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        temperature=0.2,
    )
    return create_agent(model, tools=[search_items], system_prompt=SYSTEM_PROMPT)
