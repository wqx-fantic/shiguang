from __future__ import annotations

from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.services.cost_service import CacheService, CostLogService
from app.services.storage import StorageService
from app.services.worker import TaskWorker
from app.sources.base import XHSDataSource


async def require_api_key(
    x_api_key: str = Header(default="", alias="X-API-Key"),
    settings: Settings = Depends(get_settings),
) -> None:
    """内部服务鉴权：调用方需携带 X-API-Key（见 .env COLLECTOR_API_KEY）。"""
    expected = settings.api_key
    if not expected or x_api_key != expected:
        raise AppError("UNAUTHORIZED", "无效的 API Key", status=401)


def get_session_factory(request: Request) -> async_sessionmaker:
    return request.app.state.session_factory


def get_source(request: Request) -> XHSDataSource:
    return request.app.state.source


def get_storage(request: Request) -> StorageService:
    return request.app.state.storage


def get_worker(request: Request) -> TaskWorker:
    return request.app.state.worker


def get_cost_log_service(request: Request) -> CostLogService:
    return request.app.state.cost_log_service


def get_cache_service(request: Request) -> CacheService:
    return request.app.state.cache_service
