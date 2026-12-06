from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SyncImportLog


class SyncRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def exists(
        self, user_id: uuid.UUID, client_id: str, external_id: str
    ) -> bool:
        stmt = select(SyncImportLog.id).where(
            SyncImportLog.user_id == user_id,
            SyncImportLog.client_id == client_id,
            SyncImportLog.external_id == external_id,
        )
        return (await self.session.scalars(stmt)).first() is not None

    async def add(
        self, user_id: uuid.UUID, client_id: str, entity: str, external_id: str
    ) -> None:
        self.session.add(
            SyncImportLog(
                user_id=user_id,
                client_id=client_id,
                entity=entity,
                external_id=external_id,
            )
        )
