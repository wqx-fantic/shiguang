from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ledger import LedgerAccount, LedgerBook, LedgerCategory, LedgerTransaction


class LedgerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_default_book(self, user_id: uuid.UUID) -> LedgerBook | None:
        stmt = (
            select(LedgerBook)
            .where(
                LedgerBook.user_id == user_id,
                LedgerBook.deleted_at.is_(None),
                LedgerBook.archived_at.is_(None),
            )
            .order_by(LedgerBook.is_default.desc(), LedgerBook.created_at.asc())
            .limit(1)
        )
        return (await self.session.scalars(stmt)).first()

    async def get_book_for_user(
        self, user_id: uuid.UUID, book_id: uuid.UUID
    ) -> LedgerBook | None:
        stmt = select(LedgerBook).where(
            LedgerBook.id == book_id,
            LedgerBook.user_id == user_id,
            LedgerBook.deleted_at.is_(None),
        )
        return (await self.session.scalars(stmt)).first()

    async def create_book(self, user_id: uuid.UUID, name: str = "日常账本") -> LedgerBook:
        book = LedgerBook(user_id=user_id, name=name, currency="CNY", is_default=True)
        self.session.add(book)
        await self.session.flush()
        return book

    async def list_accounts(self, book_id: uuid.UUID) -> list[LedgerAccount]:
        stmt = (
            select(LedgerAccount)
            .where(LedgerAccount.book_id == book_id, LedgerAccount.deleted_at.is_(None))
            .order_by(LedgerAccount.sort_order.asc(), LedgerAccount.created_at.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_account(
        self, user_id: uuid.UUID, account_id: uuid.UUID
    ) -> LedgerAccount | None:
        stmt = select(LedgerAccount).where(
            LedgerAccount.id == account_id,
            LedgerAccount.user_id == user_id,
            LedgerAccount.deleted_at.is_(None),
        )
        return (await self.session.scalars(stmt)).first()

    async def create_account(
        self,
        *,
        book_id: uuid.UUID,
        user_id: uuid.UUID,
        name: str,
        icon: str,
        account_type: str,
        opening_balance_cents: int,
        sort_order: int,
        is_default: bool,
    ) -> LedgerAccount:
        row = LedgerAccount(
            book_id=book_id,
            user_id=user_id,
            name=name,
            icon=icon,
            account_type=account_type,
            opening_balance_cents=opening_balance_cents,
            sort_order=sort_order,
            is_default=is_default,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def clear_default_accounts(self, book_id: uuid.UUID) -> None:
        rows = await self.list_accounts(book_id)
        for row in rows:
            row.is_default = False

    async def list_categories(
        self, book_id: uuid.UUID, direction: str | None = None
    ) -> list[LedgerCategory]:
        stmt = select(LedgerCategory).where(
            LedgerCategory.book_id == book_id,
            LedgerCategory.deleted_at.is_(None),
        )
        if direction:
            stmt = stmt.where(
                LedgerCategory.direction.in_([direction, "both"])
            )
        stmt = stmt.order_by(LedgerCategory.sort_order.asc(), LedgerCategory.created_at.asc())
        return list((await self.session.scalars(stmt)).all())

    async def get_category(
        self, user_id: uuid.UUID, category_id: uuid.UUID
    ) -> LedgerCategory | None:
        stmt = select(LedgerCategory).where(
            LedgerCategory.id == category_id,
            LedgerCategory.user_id == user_id,
            LedgerCategory.deleted_at.is_(None),
        )
        return (await self.session.scalars(stmt)).first()

    async def create_category(
        self,
        *,
        book_id: uuid.UUID,
        user_id: uuid.UUID,
        name: str,
        icon: str,
        color: str,
        direction: str,
        parent_id: uuid.UUID | None,
        sort_order: int,
    ) -> LedgerCategory:
        row = LedgerCategory(
            book_id=book_id,
            user_id=user_id,
            name=name,
            icon=icon,
            color=color,
            direction=direction,
            parent_id=parent_id,
            sort_order=sort_order,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def create_transaction(
        self,
        *,
        book_id: uuid.UUID,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        category_id: uuid.UUID,
        direction: str,
        amount_cents: int,
        occurred_at: datetime,
        note: str,
    ) -> LedgerTransaction:
        row = LedgerTransaction(
            book_id=book_id,
            user_id=user_id,
            account_id=account_id,
            category_id=category_id,
            direction=direction,
            amount_cents=amount_cents,
            occurred_at=occurred_at,
            note=note,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_transaction(
        self, user_id: uuid.UUID, txn_id: uuid.UUID
    ) -> LedgerTransaction | None:
        stmt = select(LedgerTransaction).where(
            LedgerTransaction.id == txn_id,
            LedgerTransaction.user_id == user_id,
            LedgerTransaction.deleted_at.is_(None),
        )
        return (await self.session.scalars(stmt)).first()

    async def list_between(
        self, user_id: uuid.UUID, start: datetime, end: datetime, book_id: uuid.UUID | None = None
    ) -> list[LedgerTransaction]:
        stmt = select(LedgerTransaction).where(
            LedgerTransaction.user_id == user_id,
            LedgerTransaction.occurred_at >= start,
            LedgerTransaction.occurred_at < end,
            LedgerTransaction.deleted_at.is_(None),
        )
        if book_id:
            stmt = stmt.where(LedgerTransaction.book_id == book_id)
        stmt = stmt.order_by(LedgerTransaction.occurred_at.desc())
        return list((await self.session.scalars(stmt)).all())

    async def dates_with_txns(
        self, user_id: uuid.UUID, start: datetime, end: datetime
    ) -> list[date]:
        stmt = (
            select(func.date(LedgerTransaction.occurred_at))
            .where(
                LedgerTransaction.user_id == user_id,
                LedgerTransaction.occurred_at >= start,
                LedgerTransaction.occurred_at < end,
                LedgerTransaction.deleted_at.is_(None),
            )
            .distinct()
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        return [row for row in rows if row is not None]

    async def soft_delete(self, row) -> None:
        row.deleted_at = datetime.now(UTC)
        await self.session.flush()
