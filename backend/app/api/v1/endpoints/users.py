from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.user import MeResponse, UserRead, UserUpdate
from app.services import PreferenceService, UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=MeResponse)
async def me(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> MeResponse:
    preferences = await PreferenceService(session, redis, settings).get(user.id)
    return MeResponse(user=UserRead.model_validate(user), preferences=preferences)


@router.patch("/me", response_model=UserRead)
async def update_me(
    body: UserUpdate,
    user: UserDep,
    session: DbSessionDep,
) -> UserRead:
    """修改个人资料：昵称 / 头像字符 / 修改密码。"""
    updated = await UserService(session).update_profile(user, body)
    return UserRead.model_validate(updated)
