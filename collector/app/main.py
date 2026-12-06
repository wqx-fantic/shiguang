from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app.api.deps import get_settings  # noqa: F401  (保持依赖一致)
from app.api.v1.router import router as v1_router
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import get_logger, setup_logging
from app.db.base import Base
from app.db.session import create_engine, create_session_factory
from app.services.collect_service import CollectService
from app.services.cost_service import CacheService, CostLogService
from app.services.scheduler import SchedulerLoop
from app.services.storage import StorageService
from app.services.worker import TaskWorker
from app.sources.factory import create_source

logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = get_settings()
    setup_logging("INFO")

    engine = create_engine(settings)
    session_factory = create_session_factory(engine)
    # 开发便捷：启动时自动建表；生产建议改用 Alembic 迁移
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    source = create_source(settings)
    storage = StorageService(settings.storage)
    collect_service = CollectService(
        session_factory=session_factory,
        source=source,
        storage=storage,
        download_images=settings.download_images and storage.settings.enabled,
        timeout_seconds=settings.http_timeout_seconds,
    )
    worker = TaskWorker(
        collect_service=collect_service,
        concurrency=settings.worker_concurrency,
    )
    await worker.start()

    scheduler = SchedulerLoop(
        session_factory=session_factory,
        worker=worker,
        tick_seconds=30,
    )
    await scheduler.start()

    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.source = source
    app.state.storage = storage
    app.state.worker = worker
    app.state.scheduler = scheduler
    app.state.cost_log_service = CostLogService(
        session_factory=session_factory,
        cost_per_call=settings.cost_per_call,
    )
    app.state.cache_service = CacheService(session_factory=session_factory)
    # 启动时清理过期缓存
    await app.state.cache_service.prune_expired()

    logger.info(
        "collector started: source=%s, download_images=%s, db=%s",
        settings.source,
        settings.download_images,
        settings.postgres.database,
    )
    try:
        yield
    finally:
        await scheduler.stop()
        await worker.stop()
        await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="生活工坊 · 小红书采集服务",
        description="独立采集服务：任务队列 + 数据源适配器 + 落库 + 图片转存。"
        "内部服务间调用请携带 X-API-Key。",
        version="0.1.0",
        lifespan=lifespan,
    )
    register_error_handlers(app)
    app.include_router(v1_router)

    @app.get("/healthz", tags=["health"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
