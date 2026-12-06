from __future__ import annotations

import json
import uuid
from datetime import date
from typing import Any

from redis.asyncio import Redis


def home_summary_key(user_id: uuid.UUID, day: date) -> str:
    return f"home:summary:{user_id}:{day.isoformat()}"


def journal_marks_key(user_id: uuid.UUID, year: int, month: int) -> str:
    return f"journal:marks:{user_id}:{year}:{month}"


def water_week_key(user_id: uuid.UUID, end: date) -> str:
    return f"water:week:{user_id}:{end.isoformat()}"


async def cache_get_json(redis: Redis, key: str) -> Any | None:
    raw = await redis.get(key)
    if raw is None:
        return None
    return json.loads(raw)


async def cache_set_json(redis: Redis, key: str, value: Any, ttl: int) -> None:
    encoded = json.dumps(value, ensure_ascii=False, default=str)
    await redis.set(key, encoded, ex=ttl)


async def cache_delete(redis: Redis, *keys: str) -> None:
    if keys:
        await redis.delete(*keys)
