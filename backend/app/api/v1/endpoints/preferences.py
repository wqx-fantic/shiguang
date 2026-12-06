from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.preferences import (
    PreferencesRead,
    UpdateBottomTabs,
    UpdateJournalCustomTypes,
    UpdateJournalTypes,
    UpdateWaterGoal,
)
from app.services import PreferenceService

router = APIRouter(prefix="/preferences", tags=["preferences"])


@router.get("", response_model=PreferencesRead)
async def get_preferences(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> PreferencesRead:
    return await PreferenceService(session, redis, settings).get(user.id)


@router.put("/tabs", response_model=PreferencesRead)
async def update_tabs(
    body: UpdateBottomTabs,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> PreferencesRead:
    return await PreferenceService(session, redis, settings).update_tabs(user.id, body)


@router.put("/journal-types", response_model=PreferencesRead)
async def update_journal_types(
    body: UpdateJournalTypes,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> PreferencesRead:
    return await PreferenceService(session, redis, settings).update_journal_types(user.id, body)


@router.put("/journal-custom-types", response_model=PreferencesRead)
async def update_journal_custom_types(
    body: UpdateJournalCustomTypes,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> PreferencesRead:
    return await PreferenceService(session, redis, settings).update_journal_custom_types(
        user.id, body
    )


@router.put("/water-goal", response_model=PreferencesRead)
async def update_water_goal(
    body: UpdateWaterGoal,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> PreferencesRead:
    return await PreferenceService(session, redis, settings).update_water_goal(user.id, body)
