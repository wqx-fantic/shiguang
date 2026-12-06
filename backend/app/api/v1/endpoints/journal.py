from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Query, status

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.journal import (
    JournalBodyUpsert,
    JournalBodyUpsertResponse,
    JournalCalendarResponse,
    JournalCustomCreate,
    JournalDayResponse,
    JournalDiaryCreate,
    JournalRecordRead,
)
from app.services import JournalService

router = APIRouter(prefix="/journal", tags=["journal"])


@router.get("/calendar", response_model=JournalCalendarResponse)
async def calendar(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
) -> JournalCalendarResponse:
    return await JournalService(session, redis, settings).calendar(user.id, year, month)


@router.get("/day/{day}", response_model=JournalDayResponse)
async def day_view(
    day: date,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> JournalDayResponse:
    return await JournalService(session, redis, settings).day_view(user.id, day)


@router.post("/diary", response_model=JournalRecordRead, status_code=status.HTTP_201_CREATED)
async def add_diary(
    body: JournalDiaryCreate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> JournalRecordRead:
    return await JournalService(session, redis, settings).add_diary(
        user.id, body.record_date, body
    )


@router.post("/custom", response_model=JournalRecordRead, status_code=status.HTTP_201_CREATED)
async def add_custom(
    body: JournalCustomCreate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> JournalRecordRead:
    return await JournalService(session, redis, settings).add_custom(
        user.id, body.record_date, body
    )


@router.put("/body/{day}", response_model=JournalBodyUpsertResponse)
async def upsert_body(
    day: date,
    body: JournalBodyUpsert,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> JournalBodyUpsertResponse:
    return await JournalService(session, redis, settings).upsert_body(user.id, day, body)


@router.get("/records/{record_id}", response_model=JournalRecordRead)
async def record_detail(
    record_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> JournalRecordRead:
    return await JournalService(session, redis, settings).get_record(user.id, record_id)


@router.delete("/records/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_record(
    record_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await JournalService(session, redis, settings).remove_record(user.id, record_id)
