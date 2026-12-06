from __future__ import annotations

from redis.asyncio import Redis

from app.core.config import Settings


def create_redis(settings: Settings) -> Redis:
    return Redis.from_url(
        settings.redis.url,
        decode_responses=settings.redis.decode_responses,
        health_check_interval=30,
    )


async def close_redis(client: Redis) -> None:
    await client.aclose()
