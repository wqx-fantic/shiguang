from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.home import HomeSummaryResponse
from app.services import HomeService, PreferenceService

router = APIRouter(prefix="/home", tags=["home"])


@router.get("/summary", response_model=HomeSummaryResponse)
async def summary(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
    date: date | None = Query(default=None, description="汇总日期，默认今天"),
) -> HomeSummaryResponse:
    pref = await PreferenceService(session, redis, settings).get(user.id)
    day = date or datetime.now(ZoneInfo(pref.timezone)).date()
    return await HomeService(session, redis, settings).summary(user.id, day)
