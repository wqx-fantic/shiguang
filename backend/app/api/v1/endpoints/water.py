from __future__ import annotations

import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, status

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.water import (
    WaterDayResponse,
    WaterEntryCreate,
    WaterEntryCreated,
    WaterWeekResponse,
)
from app.services import PreferenceService, WaterService

router = APIRouter(prefix="/water", tags=["water"])


@router.get("/day/{day}", response_model=WaterDayResponse)
async def day_view(
    day: date,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> WaterDayResponse:
    pref = await PreferenceService(session, redis, settings).get(user.id)
    return await WaterService(session, redis, settings).day(user.id, day, pref.timezone)


@router.get("/week", response_model=WaterWeekResponse)
async def week_view(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
    end: date | None = Query(default=None, description="结束日期，默认今天"),
) -> WaterWeekResponse:
    pref = await PreferenceService(session, redis, settings).get(user.id)
    end_day = end or datetime.now(ZoneInfo(pref.timezone)).date()
    return await WaterService(session, redis, settings).week(user.id, end_day, pref.timezone)


@router.post("/entries", response_model=WaterEntryCreated, status_code=status.HTTP_201_CREATED)
async def create_entry(
    body: WaterEntryCreate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> WaterEntryCreated:
    return await WaterService(session, redis, settings).create(user.id, body)


@router.delete("/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entry(
    entry_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await WaterService(session, redis, settings).remove(user.id, entry_id)
