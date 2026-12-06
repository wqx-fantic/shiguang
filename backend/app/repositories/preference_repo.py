from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import UserPreference


class PreferenceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, user_id: uuid.UUID) -> UserPreference | None:
        return await self.session.get(UserPreference, user_id)

    async def ensure(self, user_id: uuid.UUID) -> UserPreference:
        pref = await self.get(user_id)
        if pref is not None:
            return pref
        pref = UserPreference(user_id=user_id)
        self.session.add(pref)
        await self.session.flush()
        return pref
