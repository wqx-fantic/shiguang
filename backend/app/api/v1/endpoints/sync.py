from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.sync import ImportLocalRequest, ImportLocalResponse
from app.services import SyncService

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post("/import-local", response_model=ImportLocalResponse)
async def import_local(
    body: ImportLocalRequest,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> ImportLocalResponse:
    return await SyncService(session, redis, settings).import_local(user.id, body)
