from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import (
    cache_delete,
    cache_get_json,
    cache_set_json,
    home_summary_key,
    journal_marks_key,
    water_week_key,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.repositories import PreferenceRepository, WaterRepository
from app.schemas.water import (
    WaterDayResponse,
    WaterEntryCreate,
    WaterEntryCreated,
    WaterEntryRead,
    WaterWeekItem,
    WaterWeekResponse,
)
from app.utils.time import day_bounds, local_date


class WaterService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    async def day(self, user_id: uuid.UUID, day: date, tz: str) -> WaterDayResponse:
        start, end = day_bounds(day, tz)
        entries = await WaterRepository(self.session).list_between(user_id, start, end)
        return WaterDayResponse(
            date=day,
            total_ml=sum(entry.amount_ml for entry in entries),
            entries=[WaterEntryRead.model_validate(entry) for entry in entries],
        )

    async def week(self, user_id: uuid.UUID, end: date, tz: str) -> WaterWeekResponse:
        key = water_week_key(user_id, end)
        cached = await cache_get_json(self.redis, key)
        if cached is not None:
            return WaterWeekResponse.model_validate(cached)

        start_day = end - timedelta(days=6)
        start, _ = day_bounds(start_day, tz)
        _, end_utc = day_bounds(end, tz)
        totals = await WaterRepository(self.session).totals_by_day(
            user_id, start, end_utc, tz
        )
        total_map = dict(totals)
        items = [
            WaterWeekItem(
                date=start_day + timedelta(days=offset),
                total_ml=total_map.get(start_day + timedelta(days=offset), 0),
            )
            for offset in range(7)
        ]
        response = WaterWeekResponse(end_date=end, items=items)
        await cache_set_json(self.redis, key, response.model_dump(mode="json"), ttl=60)
        return response

    async def create(self, user_id: uuid.UUID, body: WaterEntryCreate) -> WaterEntryCreated:
        pref = await PreferenceRepository(self.session).ensure(user_id)
        recorded_at = body.recorded_at or datetime.now(UTC)
        if recorded_at.tzinfo is None:
            recorded_at = recorded_at.replace(tzinfo=UTC)
        entry = await WaterRepository(self.session).create(
            user_id, body.amount_ml, recorded_at, body.note
        )
        day = local_date(recorded_at, pref.timezone)
        start, end = day_bounds(day, pref.timezone)
        entries = await WaterRepository(self.session).list_between(user_id, start, end)
        total_day_ml = sum(item.amount_ml for item in entries)
        await self._invalidate(user_id, day)
        return WaterEntryCreated(
            id=entry.id,
            amount_ml=entry.amount_ml,
            recorded_at=entry.recorded_at,
            total_day_ml=total_day_ml,
        )

    async def remove(self, user_id: uuid.UUID, entry_id: uuid.UUID) -> None:
        entry = await WaterRepository(self.session).get_for_user(user_id, entry_id)
        if entry is None:
            raise AppError("WATER_ENTRY_NOT_FOUND", "喝水记录不存在", status=404)
        pref = await PreferenceRepository(self.session).ensure(user_id)
        day = local_date(entry.recorded_at, pref.timezone)
        await WaterRepository(self.session).soft_delete(entry)
        await self._invalidate(user_id, day)

    async def _invalidate(self, user_id: uuid.UUID, day: date) -> None:
        keys = [home_summary_key(user_id, day), journal_marks_key(user_id, day.year, day.month)]
        for offset in range(7):
            keys.append(water_week_key(user_id, day + timedelta(days=offset)))
        await cache_delete(self.redis, *keys)
