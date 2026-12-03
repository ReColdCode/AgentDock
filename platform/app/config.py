"""配置基座：环境变量/.env → 类型安全的 Settings（单例）。

设计要点（见 docs/notes/03）：
- deepseek_base_url 是配置而非代码——阶段1切 LiteLLM 时改一行配置，零代码改动；
- 所有层从这里取配置，禁止散落 os.getenv。
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # 模型接入（供应商无关：GLM/DeepSeek/OpenAI 均为 OpenAI 或 Anthropic 兼容端点；
    # 阶段1把 base_url 指向 LiteLLM 即完成切换，零代码改动）
    llm_provider: str = "anthropic"
    llm_api_key: str = ""
    llm_base_url: str = "https://open.bigmodel.cn/api/anthropic"
    llm_model_name: str = "glm-4.7"

    # 业务后台（商城 item-service）
    item_service_url: str = "http://192.168.6.97:8081"

    # 商城网关（Task5 起业务工具统一入口：Agent 作为真实客户端过 JWT 鉴权；
    # 业务流量走 hm-gateway、模型流量走 LiteLLM——双网关对称，流量治理才有抓手）
    mall_gateway_url: str = "http://192.168.6.97:15280"
    # Agent 服务账号（种子用户，见 mysql-init/04-ops-seed.sql；密码只进 .env，留空则 fail-closed）
    mall_agent_username: str = "jack"
    mall_agent_password: str = ""

    # 平台库（P1 决策①：会话唯一真相源。形如
    # mysql+aiomysql://agentdock_app:<pwd>@192.168.6.97:13306/agentdock，
    # 密码只进 .env 的 PLATFORM_DB_URL，留空则 fail-closed）
    db_url: str = ""

    # 注册包目录（Agent Hub：文件即真相，相对 platform 运行目录）
    agents_dir: str = "agents"

    # 可观测（Langfuse，可插拔——没 key 则 obs 层静默关闭）
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "http://192.168.6.97:13000"


@lru_cache
def get_settings() -> Settings:
    return Settings()


# 模块级单例：测试与业务代码可直接 import 使用
settings = get_settings()
