from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.session import get_db_session
from app.models import User
from app.repositories import UserRepository


def get_app_settings(request: Request) -> Settings:
    settings = getattr(request.app.state, "settings", None)
    return settings if settings is not None else get_settings()


def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    return request.app.state.session_factory


async def get_db(
    session_factory: Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)],
) -> AsyncGenerator[AsyncSession]:
    async for session in get_db_session(session_factory):
        yield session


def get_redis(request: Request) -> Redis:
    return request.app.state.redis


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
DbSessionDep = Annotated[AsyncSession, Depends(get_db)]
RedisDep = Annotated[Redis, Depends(get_redis)]

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
    session: DbSessionDep,
    settings: SettingsDep,
) -> User:
    if credentials is None:
        raise AppError("UNAUTHORIZED", "请先登录", status=401)
    user_id = decode_access_token(credentials.credentials, settings)
    if user_id is None:
        raise AppError("INVALID_TOKEN", "登录已过期，请重新登录", status=401)
    user = await UserRepository(session).get_by_id(user_id)
    if user is None or user.deleted_at is not None:
        raise AppError("USER_NOT_FOUND", "用户不存在", status=401)
    return user


UserDep = Annotated[User, Depends(get_current_user)]
