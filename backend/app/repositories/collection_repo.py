from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.collection import Collection


class CollectionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_items(
        self,
        user_id: uuid.UUID,
        *,
        kind: str | None = None,
        status: str | None = None,
        tag: str | None = None,
        cursor: uuid.UUID | None = None,
        limit: int = 50,
    ) -> tuple[list[Collection], uuid.UUID | None]:
        stmt = select(Collection).where(
            Collection.user_id == user_id,
            Collection.deleted_at.is_(None),
        )
        if kind:
            stmt = stmt.where(Collection.kind == kind)
        if status:
            stmt = stmt.where(Collection.status == status)
        if tag:
            stmt = stmt.where(Collection.tags.contains([tag]))
        if cursor:
            stmt = stmt.where(Collection.id < cursor)
        stmt = stmt.order_by(Collection.updated_at.desc(), Collection.id.desc()).limit(limit + 1)
        rows = list((await self.session.scalars(stmt)).all())
        next_cursor = rows[limit].id if len(rows) > limit else None
        return rows[:limit], next_cursor

    async def get(self, user_id: uuid.UUID, item_id: uuid.UUID) -> Collection | None:
        stmt = select(Collection).where(
            Collection.id == item_id,
            Collection.user_id == user_id,
            Collection.deleted_at.is_(None),
        )
        return (await self.session.scalars(stmt)).first()

    async def find_by_note_id(self, user_id: uuid.UUID, note_id: str) -> Collection | None:
        stmt = select(Collection).where(
            Collection.user_id == user_id,
            Collection.deleted_at.is_(None),
            Collection.source["note_id"].astext == note_id,
        )
        return (await self.session.scalars(stmt)).first()

    async def create(
        self,
        user_id: uuid.UUID,
        *,
        name: str,
        description: str,
        kind: str,
        status: str | None,
        tags: list[str],
        payload: dict,
        source: dict | None = None,
        images: list | None = None,
        cover_key: str | None = None,
        cover_url: str | None = None,
    ) -> Collection:
        item = Collection(
            user_id=user_id,
            name=name,
            description=description,
            kind=kind,
            status=status,
            tags=tags,
            payload=payload or {},
            source=source or {},
            images=images or [],
            cover_key=cover_key,
            cover_url=cover_url,
        )
        self.session.add(item)
        await self.session.flush()
        return item

    async def soft_delete(self, item: Collection) -> None:
        item.deleted_at = datetime.now(UTC)
