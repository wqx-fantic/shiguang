from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        return (await self.session.scalars(stmt)).first()

    async def get_by_phone(self, phone: str) -> User | None:
        stmt = select(User).where(User.phone == phone)
        return (await self.session.scalars(stmt)).first()

    async def create(
        self,
        nickname: str,
        password_hash: str,
        *,
        phone: str | None = None,
        email: str | None = None,
    ) -> User:
        user = User(
            nickname=nickname,
            phone=phone,
            email=email,
            password_hash=password_hash,
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def touch_login(self, user: User) -> None:
        user.last_login_at = datetime.now(UTC)

    async def update_profile(
        self,
        user: User,
        *,
        nickname: str | None = None,
        avatar_text: str | None = None,
        password_hash: str | None = None,
    ) -> None:
        if nickname is not None:
            user.nickname = nickname
        if avatar_text is not None:
            user.avatar_text = avatar_text
        if password_hash is not None:
            user.password_hash = password_hash
