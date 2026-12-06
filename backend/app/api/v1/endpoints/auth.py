from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import DbSessionDep, RedisDep, SettingsDep
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
)
from app.services import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> AuthResponse:
    return await AuthService(session, redis, settings).register(body)


@router.post("/login", response_model=AuthResponse)
async def login(
    body: LoginRequest,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> AuthResponse:
    return await AuthService(session, redis, settings).login(body)


@router.post("/refresh", response_model=TokenPair)
async def refresh(
    body: RefreshRequest,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> TokenPair:
    return await AuthService(session, redis, settings).refresh(body.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    body: RefreshRequest,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await AuthService(session, redis, settings).logout(body.refresh_token)
