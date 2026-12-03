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
