from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "polymer-review-mvp"
    database_url: str = "sqlite:///./polymer_review.db"
    openalex_base_url: str = "https://api.openalex.org"
    openalex_mailto: str = ""
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_model: str = "gpt-4.1-mini"
    openai_models: str = "gpt-4.1-mini,gpt-4.1"
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"
    deepseek_models: str = "deepseek-chat,deepseek-reasoner"
    moonshot_api_key: str = ""
    moonshot_base_url: str = "https://api.moonshot.cn/v1"
    moonshot_model: str = "moonshot-v1-8k"
    moonshot_models: str = "moonshot-v1-8k,kimi-k2.5,kimi-k2-0905-preview,kimi-k2-thinking"
    doubao_api_key: str = ""
    doubao_base_url: str = "https://ark.cn-beijing.volces.com/api/v3"
    doubao_model: str = "doubao-seed-1-6-251015"
    doubao_models: str = "doubao-seed-1-6-251015"
    qwen_api_key: str = ""
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = "qwen-plus"
    qwen_models: str = "qwen-plus,qwen3-max,qwen-flash"
    default_llm_provider: str = "openai"
    default_search_results: int = 20
    default_expansion_limit: int = 8
    default_extraction_limit: int = 10

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
