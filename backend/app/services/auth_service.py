from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.repositories import PreferenceRepository, RefreshTokenRepository, UserRepository
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, TokenPair
from app.schemas.user import UserRead


class AuthService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    async def register(self, body: RegisterRequest) -> AuthResponse:
        phone = body.phone.strip()
        users = UserRepository(self.session)
        if await users.get_by_phone(phone):
            raise AppError("PHONE_EXISTS", "该手机号已注册", status=409)
        user = await users.create(
            body.nickname.strip(),
            hash_password(body.password),
            phone=phone,
        )
        await PreferenceRepository(self.session).ensure(user.id)
        tokens = await self._issue_tokens(user.id)
        return AuthResponse(user=UserRead.model_validate(user), tokens=tokens)

    async def login(self, body: LoginRequest) -> AuthResponse:
        phone = body.phone.strip()
        users = UserRepository(self.session)
        user = await users.get_by_phone(phone)
        if user is None or not verify_password(body.password, user.password_hash):
            raise AppError("INVALID_CREDENTIALS", "手机号或密码错误", status=401)
        await users.touch_login(user)
        tokens = await self._issue_tokens(user.id)
        return AuthResponse(user=UserRead.model_validate(user), tokens=tokens)

    async def refresh(self, refresh_token: str) -> TokenPair:
        tokens = RefreshTokenRepository(self.session)
        record = await tokens.find_by_hash(hash_refresh_token(refresh_token))
        now = datetime.now(UTC)
        if record is None or record.revoked_at is not None or record.expires_at <= now:
            raise AppError("INVALID_REFRESH_TOKEN", "刷新令牌无效或已过期", status=401)
        await tokens.revoke(record)
        return await self._issue_tokens(record.user_id)

    async def logout(self, refresh_token: str) -> None:
        record = await RefreshTokenRepository(self.session).find_by_hash(
            hash_refresh_token(refresh_token)
        )
        if record is not None and record.revoked_at is None:
            await RefreshTokenRepository(self.session).revoke(record)

    async def _issue_tokens(self, user_id: uuid.UUID) -> TokenPair:
        access_token, expires_in = create_access_token(user_id, self.settings)
        raw_refresh = generate_refresh_token()
        expires_at = datetime.now(UTC) + timedelta(
            days=self.settings.auth.refresh_token_expire_days
        )
        await RefreshTokenRepository(self.session).create(
            user_id, hash_refresh_token(raw_refresh), expires_at
        )
        return TokenPair(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in=expires_in,
        )
