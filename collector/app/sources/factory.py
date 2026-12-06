from __future__ import annotations

from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.sources.base import XHSDataSource
from app.sources.mediacrawler import MediaCrawlerAdapter
from app.sources.mock import MockAdapter
from app.sources.tikhub import TikHubAdapter

logger = get_logger("sources.factory")


def create_source(settings: Settings) -> XHSDataSource:
    name = settings.source.lower()
    if name == "mock":
        return MockAdapter()
    if name == "tikhub":
        return TikHubAdapter(
            api_key=settings.tikhub.api_key,
            base_url=settings.tikhub.base_url,
            timeout=settings.http_timeout_seconds,
        )
    if name in ("mediacrawler", "littlecrawler"):
        return MediaCrawlerAdapter()
    raise AppError(
        "INVALID_SOURCE",
        f"未知数据源：{settings.source}（可选 mock / tikhub / mediacrawler）",
        status=500,
    )
