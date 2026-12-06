from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import JournalRecord


class JournalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_date(self, user_id: uuid.UUID, day: date) -> list[JournalRecord]:
        stmt = (
            select(JournalRecord)
            .where(
                JournalRecord.user_id == user_id,
                JournalRecord.record_date == day,
                JournalRecord.deleted_at.is_(None),
            )
            .order_by(JournalRecord.recorded_at.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def list_dates_between(
        self, user_id: uuid.UUID, start: date, end: date
    ) -> list[date]:
        stmt = (
            select(JournalRecord.record_date)
            .where(
                JournalRecord.user_id == user_id,
                JournalRecord.record_date >= start,
                JournalRecord.record_date <= end,
                JournalRecord.deleted_at.is_(None),
            )
            .distinct()
        )
        return list((await self.session.scalars(stmt)).all())

    async def list_kinds_between(
        self, user_id: uuid.UUID, start: date, end: date
    ) -> list[tuple[date, str]]:
        """返回区间内 (日期, 记录类型) 去重对，用于日历彩色类型条。"""
        stmt = (
            select(JournalRecord.record_date, JournalRecord.kind)
            .where(
                JournalRecord.user_id == user_id,
                JournalRecord.record_date >= start,
                JournalRecord.record_date <= end,
                JournalRecord.deleted_at.is_(None),
            )
            .distinct()
        )
        return list((await self.session.execute(stmt)).all())

    async def get_for_user(
        self, user_id: uuid.UUID, record_id: uuid.UUID
    ) -> JournalRecord | None:
        stmt = select(JournalRecord).where(
            JournalRecord.id == record_id,
            JournalRecord.user_id == user_id,
            JournalRecord.deleted_at.is_(None),
        )
        return (await self.session.scalars(stmt)).first()

    async def create(
        self,
        user_id: uuid.UUID,
        kind: str,
        record_date: date,
        title: str,
        summary: str,
        payload: dict[str, Any],
        recorded_at: datetime | None,
    ) -> JournalRecord:
        record = JournalRecord(
            user_id=user_id,
            kind=kind,
            record_date=record_date,
            title=title,
            summary=summary,
            payload=payload,
            recorded_at=recorded_at,
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def soft_delete_body_for_date(self, user_id: uuid.UUID, day: date) -> None:
        now = datetime.now(UTC)
        stmt = (
            update(JournalRecord)
            .where(
                JournalRecord.user_id == user_id,
                JournalRecord.record_date == day,
                JournalRecord.kind.in_(["period", "intimacy"]),
                JournalRecord.deleted_at.is_(None),
            )
            .values(deleted_at=now)
        )
        await self.session.execute(stmt)

    async def soft_delete(self, record: JournalRecord) -> None:
        record.deleted_at = datetime.now(UTC)
