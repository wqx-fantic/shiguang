from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.redis import close_redis, create_redis
from app.db.session import close_db, create_engine, create_session_factory
from app.services.ai.indexing import run_sweeper
from app.services.bootstrap_service import ensure_default_user

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    setup_logging(settings)

    engine: AsyncEngine = create_engine(settings)
    session_factory: async_sessionmaker[AsyncSession] = create_session_factory(engine)
    redis: Redis = create_redis(settings)

    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.redis = redis

    logger.info("Starting %s [%s]", settings.app.name, settings.app.env)
    async with session_factory() as session:
        await ensure_default_user(session, settings)
        await session.commit()

    # 检索索引补齐：只在开了 AI 时才起，否则白白付出 jieba 词典的常驻内存
    sweeper: asyncio.Task[None] | None = None
    if settings.ai.enabled:
        sweeper = asyncio.create_task(run_sweeper(session_factory))

    try:
        yield
    finally:
        if sweeper is not None:
            sweeper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sweeper
        await close_redis(redis)
        await close_db(engine)
        logger.info("Shutdown complete")
