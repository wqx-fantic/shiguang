from __future__ import annotations

import time
import uuid

from redis.asyncio import Redis

from app.core.errors import AppError

WINDOW_SECONDS = 60
READ_LIMIT = 300
WRITE_LIMIT = 60


async def check_rate_limit(redis: Redis, key: str, limit: int) -> None:
    zkey = f"ratelimit:{key}"
    now = time.time()
    await redis.zremrangebyscore(zkey, "-inf", now - WINDOW_SECONDS)
    count = await redis.zcard(zkey)
    if count >= limit:
        raise AppError("RATE_LIMITED", "请求过于频繁，请稍后再试", status=429)
    await redis.zadd(zkey, {str(uuid.uuid4()): now})
    await redis.expire(zkey, WINDOW_SECONDS + 1)
