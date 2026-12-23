"""SignalLens 本地配置。"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "dev"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    data_dir: Path = Path("./data")
    database_url: str = "sqlite:///./data/signallens.db"
    log_level: str = "INFO"

    # 可选 LLM
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    llm_enabled: str = "off"  # off=只用规则解释；auto=有可用 LLM 时尝试（引用校验失败自动回退规则）
    llm_request_timeout_seconds: int = 60
    llm_provider_order: str = "ollama,deepseek"
    ollama_base_url: str = "http://127.0.0.1:11434/v1"
    ollama_model: str = "qwen2.5:7b"

    # 可选商业搜索（默认关闭、BYOK）
    search_provider_order: str = "tavily,brave,exa"  # 旧字段，保留兼容；实际生效的是 search_source_order
    search_source_order: str = "cninfo,google_news,sec_edgar,ccgp,china_media,tavily,brave,exa,duckduckgo_html"
    tavily_api_key: str = ""
    brave_search_api_key: str = ""
    exa_api_key: str = ""
    serper_api_key: str = ""
    serpapi_api_key: str = ""
    search_max_queries_per_run: int = 8
    search_max_results_per_query: int = 8

    # SEC EDGAR fair access
    sec_user_agent: str = "SignalLens/0.1 (contact: you@example.com)"

    # Webhook
    webhook_url: str = ""
    webhook_secret: str = ""
    webhook_timeout_seconds: int = 10
    webhook_max_attempts: int = 5

    # 来源策略与 HTTP
    allow_unreviewed_tier1: bool = False
    robots_unknown_policy: str = "deny"
    http_cache_ttl_seconds: int = 3600
    http_min_interval_seconds: float = 0.5

    # 运行与导出
    run_hard_timeout_seconds: int = 3600
    export_max_rows: int = 10000
    start_background_workers: bool = True
    static_dir: str = ""  # 静态前端目录（打包后为 out/）；为空则自动探测 apps/web/out


@lru_cache
def get_settings() -> Settings:
    """读取配置（进程内缓存）。"""
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return settings
