from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import Date, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import WaterEntry


class WaterRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_between(
        self, user_id: uuid.UUID, start: datetime, end: datetime
    ) -> list[WaterEntry]:
        stmt = (
            select(WaterEntry)
            .where(
                WaterEntry.user_id == user_id,
                WaterEntry.recorded_at >= start,
                WaterEntry.recorded_at < end,
                WaterEntry.deleted_at.is_(None),
            )
            .order_by(WaterEntry.recorded_at.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def totals_by_day(
        self, user_id: uuid.UUID, start: datetime, end: datetime, tz: str
    ) -> list[tuple[date, int]]:
        day_expr = func.date_trunc("day", WaterEntry.recorded_at.op("AT TIME ZONE")(tz)).cast(Date)
        stmt = (
            select(day_expr.label("day"), func.sum(WaterEntry.amount_ml).label("total"))
            .where(
                WaterEntry.user_id == user_id,
                WaterEntry.recorded_at >= start,
                WaterEntry.recorded_at < end,
                WaterEntry.deleted_at.is_(None),
            )
            .group_by(day_expr)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(row.day, int(row.total)) for row in rows]

    async def get_for_user(self, user_id: uuid.UUID, entry_id: uuid.UUID) -> WaterEntry | None:
        stmt = select(WaterEntry).where(
            WaterEntry.id == entry_id,
            WaterEntry.user_id == user_id,
            WaterEntry.deleted_at.is_(None),
        )
        return (await self.session.scalars(stmt)).first()

    async def create(
        self,
        user_id: uuid.UUID,
        amount_ml: int,
        recorded_at: datetime,
        note: str,
    ) -> WaterEntry:
        entry = WaterEntry(
            user_id=user_id,
            amount_ml=amount_ml,
            recorded_at=recorded_at,
            note=note,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def soft_delete(self, entry: WaterEntry) -> None:
        entry.deleted_at = datetime.now(UTC)
