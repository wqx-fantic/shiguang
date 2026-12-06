from __future__ import annotations

from functools import lru_cache

from pydantic import SecretStr, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = ".env"
_ENV_FILE_ENCODING = "utf-8"


class PostgresSettings(BaseSettings):
    host: str = "localhost"
    port: int = 5432
    user: str = "shiguang"
    password: SecretStr = SecretStr("shiguang")
    database: str = "shiguang_collect"

    model_config = SettingsConfigDict(
        env_prefix="POSTGRES_",
        env_file=_ENV_FILE,
        env_file_encoding=_ENV_FILE_ENCODING,
        extra="ignore",
    )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def async_url(self) -> str:
        password = self.password.get_secret_value()
        return (
            f"postgresql+asyncpg://{self.user}:{password}"
            f"@{self.host}:{self.port}/{self.database}"
        )


class StorageSettings(BaseSettings):
    endpoint_url: str = "http://localhost:9000"
    access_key: str = "shiguang"
    secret_key: SecretStr = SecretStr("shiguang123")
    bucket: str = "shiguang"
    region: str = "us-east-1"
    public_base_url: str = "http://localhost:9000/shiguang"
    # 图片对象 key 前缀
    key_prefix: str = "xhs"

    model_config = SettingsConfigDict(
        env_prefix="STORAGE_",
        env_file=_ENV_FILE,
        env_file_encoding=_ENV_FILE_ENCODING,
        extra="ignore",
    )

    @property
    def enabled(self) -> bool:
        return bool(
            self.endpoint_url and self.access_key and self.secret_key and self.bucket
        )


class TikHubSettings(BaseSettings):
    api_key: str = ""
    base_url: str = "https://api.tikhub.io"

    model_config = SettingsConfigDict(
        env_prefix="TIKHUB_",
        env_file=_ENV_FILE,
        env_file_encoding=_ENV_FILE_ENCODING,
        extra="ignore",
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="COLLECTOR_",
        extra="ignore",
    )

    host: str = "0.0.0.0"
    port: int = 8100
    reload: bool = False
    # 内部服务鉴权 Key（请求头 X-API-Key）
    api_key: str = "dev-collector-key"
    # 数据源：mock | tikhub | mediacrawler
    source: str = "mock"
    download_images: bool = True
    # 单任务最多采集页数上限（防误配）
    max_pages_limit: int = 20
    # worker 并发任务数
    worker_concurrency: int = 1
    # 请求外部接口超时
    http_timeout_seconds: float = 20.0
    # TikHub 单次调用估算单价（USD），用于费用日志；可按实际账单调整
    cost_per_call: float = 0.001
    # 搜索结果缓存时长（秒）
    search_cache_ttl: int = 900
    # 笔记详情（预览）缓存时长（秒）
    preview_cache_ttl: int = 3600

    postgres: PostgresSettings = PostgresSettings()
    storage: StorageSettings = StorageSettings()
    tikhub: TikHubSettings = TikHubSettings()


@lru_cache
def get_settings() -> Settings:
    return Settings()
