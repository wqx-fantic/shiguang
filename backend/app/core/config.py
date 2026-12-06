from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, SecretStr, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Invalid YAML config: {path}")
    return data


class AppSettings(BaseModel):
    name: str = "生活工坊 API"
    env: str = "development"
    debug: bool = False
    secret_key: SecretStr = Field(
        default=SecretStr("change-me-in-production-0123456789abcdef")
    )
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])


class DefaultUserSettings(BaseModel):
    enabled: bool = True
    phone: str = "13800000000"
    password: str = "change-me"
    nickname: str = "拾光"


class AuthSettings(BaseModel):
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 525600
    refresh_token_expire_days: int = 365
    default_user: DefaultUserSettings = Field(default_factory=DefaultUserSettings)


class StorageSettings(BaseModel):
    endpoint_url: str = ""
    access_key: str = ""
    secret_key: str = ""
    bucket: str = ""
    region: str = ""
    public_base_url: str = ""

    @property
    def enabled(self) -> bool:
        return bool(self.endpoint_url and self.access_key and self.secret_key and self.bucket)


class ServerSettings(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000
    reload: bool = False


class PostgresSettings(BaseModel):
    host: str = "localhost"
    port: int = 5432
    user: str = "shiguang"
    password: SecretStr = Field(default=SecretStr("shiguang"))
    database: str = "shiguang"
    pool_size: int = 5
    max_overflow: int = 10
    echo: bool = False

    @computed_field
    @property
    def async_url(self) -> str:
        password = self.password.get_secret_value()
        return (
            f"postgresql+asyncpg://{self.user}:{password}"
            f"@{self.host}:{self.port}/{self.database}"
        )

class RedisSettings(BaseModel):
    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: SecretStr | None = None
    decode_responses: bool = True

    @computed_field
    @property
    def url(self) -> str:
        password = self.password.get_secret_value() if self.password else None
        if password:
            return f"redis://:{password}@{self.host}:{self.port}/{self.db}"
        return f"redis://{self.host}:{self.port}/{self.db}"


class LoggingSettings(BaseModel):
    level: str = "INFO"
    json_logs: bool = False


class CollectorSettings(BaseModel):
    """小红书采集服务（collector/）内部调用配置。"""

    base_url: str = "http://localhost:8100/v1"
    api_key: str = "dev-collector-key"
    timeout_seconds: float = 20.0


class AISettings(BaseModel):
    """OpenAI 兼容的对话接口。主选 DeepSeek，智谱放在 fallback_*。密钥为空时助手停用。"""

    api_key: SecretStr = Field(default=SecretStr(""))
    base_url: str = "https://api.deepseek.com"

    # 主力对话模型。实测：
    # - glm-4.6v-flash / glm-4.7-flash 免费流式额度易 429（错误码 1305）
    # - glm-4.5-flash 偶发超时；默认走更稳的 glm-4-flash，限流时回退 fallback
    chat_model: str = "deepseek-flash"
    # 同一服务商上的备用模型名。跨服务商备用走下面的 fallback_*。
    chat_model_fallback: str = ""
    vision_model: str = "deepseek-flash"
    # 主模型失败且还没向用户输出时，改用这组凭据。默认留给智谱。
    fallback_api_key: SecretStr = Field(default=SecretStr(""))
    fallback_base_url: str = ""
    fallback_chat_model: str = ""

    # 思维链一律关闭。2026-08-21 在生产网络上做过对照实验（9 类问题 × 3 次 × 两种配置）：
    #   关：行为正确 27/27，平均首字 0.32s
    #   开：行为正确 27/27，平均首字 5.23s（最差 24s）
    # 工具选择准确率完全相同，思维链只是把首字延迟放大了 16 倍。
    # 早期「关掉就不调工具」的结论是被限流错误（1305）误导得出的，已推翻。
    # 留成开关是为了换模型时能直接对照复测，不必改代码。
    enable_thinking: bool = False

    request_timeout_seconds: float = 120.0
    max_retries: int = 2
    max_tool_rounds: int = 5
    max_output_tokens: int = 1500

    # 会话历史保留的消息轮数与 Redis 过期时间
    history_turns: int = 12
    # 2026-08-24 产品确认：历史会话列表要能回溯更久，7 天 → 30 天
    session_ttl_seconds: int = 60 * 60 * 24 * 30
    # 逗号分隔的 MCP 地址，空则不连接。环境变量 AI_MCP_URLS。
    mcp_urls: list[str] = Field(default_factory=list)

    @property
    def enabled(self) -> bool:
        return bool(self.api_key.get_secret_value())


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")

    app: AppSettings = Field(default_factory=AppSettings)
    auth: AuthSettings = Field(default_factory=AuthSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    server: ServerSettings = Field(default_factory=ServerSettings)
    postgres: PostgresSettings = Field(default_factory=PostgresSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    collector: CollectorSettings = Field(default_factory=CollectorSettings)
    ai: AISettings = Field(default_factory=AISettings)

    @classmethod
    def from_yaml(cls, env: str | None = None) -> Settings:
        env_name = env or "development"
        merged = _load_yaml(CONFIG_DIR / "default.yaml")
        merged = _deep_merge(merged, _load_yaml(CONFIG_DIR / f"{env_name}.yaml"))
        merged.setdefault("app", {})["env"] = env_name
        return cls(app_env=env_name, **merged)


def _load_backend_dotenv() -> None:
    """本机 uvicorn 不会读 deploy/.env。把 backend/.env 灌进进程，Docker 已注入的变量不覆盖。"""
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


@lru_cache
def get_settings() -> Settings:
    import os

    _load_backend_dotenv()
    env = os.getenv("APP_ENV", "development")
    settings = Settings.from_yaml(env)

    # 环境变量覆盖（便于 Docker / 生产部署）
    if secret := os.getenv("APP_SECRET_KEY"):
        settings.app.secret_key = SecretStr(secret)
    if pg_host := os.getenv("POSTGRES_HOST"):
        settings.postgres.host = pg_host
    if pg_port := os.getenv("POSTGRES_PORT"):
        settings.postgres.port = int(pg_port)
    if pg_user := os.getenv("POSTGRES_USER"):
        settings.postgres.user = pg_user
    if pg_password := os.getenv("POSTGRES_PASSWORD"):
        settings.postgres.password = SecretStr(pg_password)
    if pg_db := os.getenv("POSTGRES_DB"):
        settings.postgres.database = pg_db
    if redis_host := os.getenv("REDIS_HOST"):
        settings.redis.host = redis_host
    if redis_port := os.getenv("REDIS_PORT"):
        settings.redis.port = int(redis_port)
    if redis_password := os.getenv("REDIS_PASSWORD"):
        settings.redis.password = SecretStr(redis_password) if redis_password else None
    if auth_algorithm := os.getenv("AUTH_ALGORITHM"):
        settings.auth.algorithm = auth_algorithm
    if access_minutes := os.getenv("AUTH_ACCESS_TOKEN_EXPIRE_MINUTES"):
        settings.auth.access_token_expire_minutes = int(access_minutes)
    if refresh_days := os.getenv("AUTH_REFRESH_TOKEN_EXPIRE_DAYS"):
        settings.auth.refresh_token_expire_days = int(refresh_days)
    if storage_endpoint := os.getenv("STORAGE_ENDPOINT_URL"):
        settings.storage.endpoint_url = storage_endpoint
    if storage_access_key := os.getenv("STORAGE_ACCESS_KEY"):
        settings.storage.access_key = storage_access_key
    if storage_secret_key := os.getenv("STORAGE_SECRET_KEY"):
        settings.storage.secret_key = storage_secret_key
    if storage_bucket := os.getenv("STORAGE_BUCKET"):
        settings.storage.bucket = storage_bucket
    if storage_region := os.getenv("STORAGE_REGION"):
        settings.storage.region = storage_region
    if storage_public_base_url := os.getenv("STORAGE_PUBLIC_BASE_URL"):
        settings.storage.public_base_url = storage_public_base_url
    if collector_base := os.getenv("COLLECTOR_BASE_URL"):
        settings.collector.base_url = collector_base
    if collector_key := os.getenv("COLLECTOR_API_KEY"):
        settings.collector.api_key = collector_key
    if ai_key := os.getenv("AI_API_KEY"):
        settings.ai.api_key = SecretStr(ai_key)
    if ai_base := os.getenv("AI_BASE_URL"):
        settings.ai.base_url = ai_base
    if ai_model := os.getenv("AI_CHAT_MODEL"):
        settings.ai.chat_model = ai_model
    if ai_fallback := os.getenv("AI_CHAT_MODEL_FALLBACK"):
        settings.ai.chat_model_fallback = ai_fallback
    if ai_vision := os.getenv("AI_VISION_MODEL"):
        settings.ai.vision_model = ai_vision
    if fallback_key := os.getenv("AI_FALLBACK_API_KEY"):
        settings.ai.fallback_api_key = SecretStr(fallback_key)
    if fallback_base := os.getenv("AI_FALLBACK_BASE_URL"):
        settings.ai.fallback_base_url = fallback_base
    if fallback_model := os.getenv("AI_FALLBACK_CHAT_MODEL"):
        settings.ai.fallback_chat_model = fallback_model
    if mcp_urls := os.getenv("AI_MCP_URLS"):
        settings.ai.mcp_urls = [item.strip() for item in mcp_urls.split(",") if item.strip()]
    if cors_origins := os.getenv("APP_CORS_ORIGINS"):
        settings.app.cors_origins = [
            origin.strip() for origin in cors_origins.split(",") if origin.strip()
        ]

    return settings
