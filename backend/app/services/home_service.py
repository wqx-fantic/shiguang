from __future__ import annotations

import uuid
from datetime import date

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache_get_json, cache_set_json, home_summary_key
from app.core.config import Settings
from app.repositories import (
    CollectionRepository,
    PreferenceRepository,
    TodoRepository,
    WaterRepository,
)
from app.schemas.home import (
    ActiveProjectSummary,
    HomeSummaryResponse,
    TodoSummary,
    TodoSummaryItem,
    WaterSummary,
)
from app.utils.time import day_bounds


class HomeService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    async def summary(self, user_id: uuid.UUID, day: date) -> HomeSummaryResponse:
        key = home_summary_key(user_id, day)
        cached = await cache_get_json(self.redis, key)
        if cached is not None:
            return HomeSummaryResponse.model_validate(cached)

        pref = await PreferenceRepository(self.session).ensure(user_id)
        start, end = day_bounds(day, pref.timezone)
        water_entries = await WaterRepository(self.session).list_between(user_id, start, end)
        total_ml = sum(entry.amount_ml for entry in water_entries)
        percent = round(total_ml / pref.water_goal_ml, 4) if pref.water_goal_ml else 0.0

        today_todos = await TodoRepository(self.session).list(user_id, due_date=day, done=False)
        pending_count = await TodoRepository(self.session).count_pending(user_id)
        active_rows, _ = await CollectionRepository(self.session).list_items(
            user_id, kind="crochet", status="in_progress", limit=1
        )
        active = active_rows[0] if active_rows else None

        response = HomeSummaryResponse(
            date=day,
            water=WaterSummary(
                goal_ml=pref.water_goal_ml,
                total_ml=total_ml,
                percent=min(percent, 1.0),
            ),
            todos=TodoSummary(
                pending_count=pending_count,
                today_items=[
                    TodoSummaryItem(
                        id=todo.id,
                        title=todo.title,
                        priority=todo.priority,
                        due=todo.due_date,
                    )
                    for todo in today_todos[:5]
                ],
            ),
            crochet=ActiveProjectSummary(
                id=active.id,
                name=active.name,
                status=active.status or "in_progress",
                cover_url=active.cover_url
                or (
                    self._public_url(active.cover_key)
                    if active and active.cover_key
                    else None
                ),
            )
            if active
            else None,
        )
        await cache_set_json(self.redis, key, response.model_dump(mode="json"), ttl=30)
        return response

    def _public_url(self, object_key: str) -> str:
        storage = self.settings.storage
        if storage.public_base_url:
            return f"{storage.public_base_url.rstrip('/')}/{object_key}"
        if storage.endpoint_url:
            return f"{storage.endpoint_url.rstrip('/')}/{storage.bucket}/{object_key}"
        return object_key
