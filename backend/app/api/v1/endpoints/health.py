from __future__ import annotations

from fastapi import APIRouter
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSessionDep, RedisDep, SettingsDep
from app.schemas.health import HealthResponse, MessageResponse, ReadyResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(settings: SettingsDep) -> HealthResponse:
    return HealthResponse(service=settings.app.name, env=settings.app.env)


@router.get("/ready", response_model=ReadyResponse)
async def ready(db: DbSessionDep, redis: RedisDep) -> ReadyResponse:
    postgres_status = await _check_postgres(db)
    redis_status = await _check_redis(redis)
    overall = "ok" if postgres_status == "ok" and redis_status == "ok" else "degraded"
    return ReadyResponse(status=overall, postgres=postgres_status, redis=redis_status)


@router.get("/ping", response_model=MessageResponse)
async def ping(redis: RedisDep) -> MessageResponse:
    await redis.set("ping", "pong", ex=30)
    value = await redis.get("ping")
    return MessageResponse(message=value or "pong")


async def _check_postgres(db: AsyncSession) -> str:
    try:
        await db.execute(text("SELECT 1"))
        return "ok"
    except Exception:
        return "error"


async def _check_redis(redis: Redis) -> str:
    try:
        pong = await redis.ping()
        return "ok" if pong else "error"
    except Exception:
        return "error"
