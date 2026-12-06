from __future__ import annotations

import re
import uuid
from datetime import UTC, date, datetime

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache_delete, journal_marks_key
from app.core.config import Settings
from app.core.errors import AppError
from app.repositories.ledger_repo import LedgerRepository
from app.repositories.preference_repo import PreferenceRepository
from app.schemas.ledger import (
    LedgerAccountCreate,
    LedgerAccountRead,
    LedgerAccountUpdate,
    LedgerBookBundle,
    LedgerBookRead,
    LedgerBookUpdate,
    LedgerCategoryCreate,
    LedgerCategoryRead,
    LedgerCategoryUpdate,
    LedgerDayResponse,
    LedgerMonthSummary,
    LedgerTransactionCreate,
    LedgerTransactionRead,
    LedgerTransactionUpdate,
)
from app.utils.time import day_bounds, month_bounds

ICON_RE = re.compile(r"^[a-z0-9_]{1,40}$")
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{3,8}$")

DEFAULT_ACCOUNTS = [
    ("现金", "payments", "cash", True),
    ("微信", "chat", "ewallet", False),
    ("支付宝", "account_balance_wallet", "ewallet", False),
]

DEFAULT_EXPENSE = [
    ("餐饮", "restaurant", "#C98A2D"),
    ("交通", "directions_bus", "#6B7FBF"),
    ("购物", "shopping_bag", "#8B6BB0"),
    ("日用", "cleaning_services", "#4A9B8C"),
    ("居住", "home", "#7A8B6F"),
    ("娱乐", "sports_esports", "#B07A5C"),
    ("医疗", "medical_services", "#C04A32"),
    ("社交", "groups", "#5B8A72"),
    ("学习", "menu_book", "#6B7FBF"),
    ("其他支出", "more_horiz", "#ADB4A7"),
]

DEFAULT_INCOME = [
    ("工资", "work", "#45683C"),
    ("红包", "redeem", "#C04A32"),
    ("兼职", "handshake", "#4A9B8C"),
    ("其他收入", "savings", "#5B8A72"),
]


class LedgerService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    async def ensure_book(self, user_id: uuid.UUID) -> LedgerBookBundle:
        repo = LedgerRepository(self.session)
        book = await repo.get_default_book(user_id)
        if book is None:
            book = await repo.create_book(user_id)
            for i, (name, icon, atype, is_def) in enumerate(DEFAULT_ACCOUNTS):
                await repo.create_account(
                    book_id=book.id,
                    user_id=user_id,
                    name=name,
                    icon=icon,
                    account_type=atype,
                    opening_balance_cents=0,
                    sort_order=i,
                    is_default=is_def,
                )
            for i, (name, icon, color) in enumerate(DEFAULT_EXPENSE):
                await repo.create_category(
                    book_id=book.id,
                    user_id=user_id,
                    name=name,
                    icon=icon,
                    color=color,
                    direction="expense",
                    parent_id=None,
                    sort_order=i,
                )
            for i, (name, icon, color) in enumerate(DEFAULT_INCOME):
                await repo.create_category(
                    book_id=book.id,
                    user_id=user_id,
                    name=name,
                    icon=icon,
                    color=color,
                    direction="income",
                    parent_id=None,
                    sort_order=i,
                )
        accounts = await repo.list_accounts(book.id)
        categories = await repo.list_categories(book.id)
        return LedgerBookBundle(
            book=LedgerBookRead.model_validate(book),
            accounts=[LedgerAccountRead.model_validate(a) for a in accounts],
            categories=[LedgerCategoryRead.model_validate(c) for c in categories],
        )

    async def update_book(self, user_id: uuid.UUID, body: LedgerBookUpdate) -> LedgerBookRead:
        bundle = await self.ensure_book(user_id)
        repo = LedgerRepository(self.session)
        book = await repo.get_book_for_user(user_id, bundle.book.id)
        assert book is not None
        if body.name is not None:
            book.name = body.name.strip()
        return LedgerBookRead.model_validate(book)

    async def create_account(
        self, user_id: uuid.UUID, body: LedgerAccountCreate
    ) -> LedgerAccountRead:
        bundle = await self.ensure_book(user_id)
        repo = LedgerRepository(self.session)
        if not ICON_RE.match(body.icon):
            raise AppError("INVALID_ICON", "图标名不合法", status=400)
        if body.is_default:
            await repo.clear_default_accounts(bundle.book.id)
        accounts = await repo.list_accounts(bundle.book.id)
        row = await repo.create_account(
            book_id=bundle.book.id,
            user_id=user_id,
            name=body.name.strip(),
            icon=body.icon,
            account_type=body.account_type,
            opening_balance_cents=body.opening_balance_cents,
            sort_order=len(accounts),
            is_default=body.is_default or not accounts,
        )
        return LedgerAccountRead.model_validate(row)

    async def update_account(
        self, user_id: uuid.UUID, account_id: uuid.UUID, body: LedgerAccountUpdate
    ) -> LedgerAccountRead:
        repo = LedgerRepository(self.session)
        row = await repo.get_account(user_id, account_id)
        if row is None:
            raise AppError("LEDGER_ACCOUNT_NOT_FOUND", "账户不存在", status=404)
        changes = body.model_dump(exclude_unset=True)
        if "icon" in changes and not ICON_RE.match(changes["icon"]):
            raise AppError("INVALID_ICON", "图标名不合法", status=400)
        if changes.get("is_default"):
            await repo.clear_default_accounts(row.book_id)
        for field, value in changes.items():
            if field == "name" and isinstance(value, str):
                value = value.strip()
            setattr(row, field, value)
        return LedgerAccountRead.model_validate(row)

    async def remove_account(self, user_id: uuid.UUID, account_id: uuid.UUID) -> None:
        repo = LedgerRepository(self.session)
        row = await repo.get_account(user_id, account_id)
        if row is None:
            raise AppError("LEDGER_ACCOUNT_NOT_FOUND", "账户不存在", status=404)
        accounts = await repo.list_accounts(row.book_id)
        if len(accounts) <= 1:
            raise AppError("LEDGER_ACCOUNT_REQUIRED", "至少保留一个账户", status=400)
        await repo.soft_delete(row)

    async def create_category(
        self, user_id: uuid.UUID, body: LedgerCategoryCreate
    ) -> LedgerCategoryRead:
        bundle = await self.ensure_book(user_id)
        repo = LedgerRepository(self.session)
        if not ICON_RE.match(body.icon):
            raise AppError("INVALID_ICON", "图标名不合法", status=400)
        if not COLOR_RE.match(body.color):
            raise AppError("INVALID_COLOR", "颜色不合法", status=400)
        cats = await repo.list_categories(bundle.book.id)
        row = await repo.create_category(
            book_id=bundle.book.id,
            user_id=user_id,
            name=body.name.strip(),
            icon=body.icon,
            color=body.color,
            direction=body.direction,
            parent_id=body.parent_id,
            sort_order=len(cats),
        )
        return LedgerCategoryRead.model_validate(row)

    async def update_category(
        self, user_id: uuid.UUID, category_id: uuid.UUID, body: LedgerCategoryUpdate
    ) -> LedgerCategoryRead:
        repo = LedgerRepository(self.session)
        row = await repo.get_category(user_id, category_id)
        if row is None:
            raise AppError("LEDGER_CATEGORY_NOT_FOUND", "分类不存在", status=404)
        changes = body.model_dump(exclude_unset=True)
        if "icon" in changes and not ICON_RE.match(changes["icon"]):
            raise AppError("INVALID_ICON", "图标名不合法", status=400)
        if "color" in changes and not COLOR_RE.match(changes["color"]):
            raise AppError("INVALID_COLOR", "颜色不合法", status=400)
        for field, value in changes.items():
            if field == "name" and isinstance(value, str):
                value = value.strip()
            setattr(row, field, value)
        return LedgerCategoryRead.model_validate(row)

    async def remove_category(self, user_id: uuid.UUID, category_id: uuid.UUID) -> None:
        repo = LedgerRepository(self.session)
        row = await repo.get_category(user_id, category_id)
        if row is None:
            raise AppError("LEDGER_CATEGORY_NOT_FOUND", "分类不存在", status=404)
        await repo.soft_delete(row)

    async def create_transaction(
        self, user_id: uuid.UUID, body: LedgerTransactionCreate
    ) -> LedgerTransactionRead:
        bundle = await self.ensure_book(user_id)
        repo = LedgerRepository(self.session)
        account = await repo.get_account(user_id, body.account_id)
        category = await repo.get_category(user_id, body.category_id)
        if account is None or account.book_id != bundle.book.id:
            raise AppError("LEDGER_ACCOUNT_NOT_FOUND", "账户不存在", status=404)
        if category is None or category.book_id != bundle.book.id:
            raise AppError("LEDGER_CATEGORY_NOT_FOUND", "分类不存在", status=404)
        if category.direction not in (body.direction, "both"):
            raise AppError("LEDGER_CATEGORY_MISMATCH", "分类与收支方向不匹配", status=400)

        occurred_at = body.occurred_at or datetime.now(UTC)
        if occurred_at.tzinfo is None:
            occurred_at = occurred_at.replace(tzinfo=UTC)

        row = await repo.create_transaction(
            book_id=bundle.book.id,
            user_id=user_id,
            account_id=body.account_id,
            category_id=body.category_id,
            direction=body.direction,
            amount_cents=body.amount_cents,
            occurred_at=occurred_at,
            note=body.note.strip(),
        )
        await self._invalidate(user_id, occurred_at)
        return self._txn_read(row, account.name, category.name, category.icon, category.color)

    async def update_transaction(
        self, user_id: uuid.UUID, txn_id: uuid.UUID, body: LedgerTransactionUpdate
    ) -> LedgerTransactionRead:
        repo = LedgerRepository(self.session)
        row = await repo.get_transaction(user_id, txn_id)
        if row is None:
            raise AppError("LEDGER_TXN_NOT_FOUND", "流水不存在", status=404)
        old_at = row.occurred_at
        changes = body.model_dump(exclude_unset=True)
        if "account_id" in changes:
            account = await repo.get_account(user_id, changes["account_id"])
            if account is None or account.book_id != row.book_id:
                raise AppError("LEDGER_ACCOUNT_NOT_FOUND", "账户不存在", status=404)
        if "category_id" in changes or "direction" in changes:
            cat_id = changes.get("category_id", row.category_id)
            direction = changes.get("direction", row.direction)
            category = await repo.get_category(user_id, cat_id)
            if category is None or category.book_id != row.book_id:
                raise AppError("LEDGER_CATEGORY_NOT_FOUND", "分类不存在", status=404)
            if category.direction not in (direction, "both"):
                raise AppError("LEDGER_CATEGORY_MISMATCH", "分类与收支方向不匹配", status=400)
        for field, value in changes.items():
            if field == "note" and isinstance(value, str):
                value = value.strip()
            if field == "occurred_at" and value is not None and value.tzinfo is None:
                value = value.replace(tzinfo=UTC)
            setattr(row, field, value)
        await self._invalidate(user_id, old_at)
        await self._invalidate(user_id, row.occurred_at)
        return await self._enrich_txn(user_id, row)

    async def remove_transaction(self, user_id: uuid.UUID, txn_id: uuid.UUID) -> None:
        repo = LedgerRepository(self.session)
        row = await repo.get_transaction(user_id, txn_id)
        if row is None:
            raise AppError("LEDGER_TXN_NOT_FOUND", "流水不存在", status=404)
        occurred_at = row.occurred_at
        await repo.soft_delete(row)
        await self._invalidate(user_id, occurred_at)

    async def day_view(self, user_id: uuid.UUID, day: date) -> LedgerDayResponse:
        await self.ensure_book(user_id)
        pref = await PreferenceRepository(self.session).ensure(user_id)
        start, end = day_bounds(day, pref.timezone)
        repo = LedgerRepository(self.session)
        rows = await repo.list_between(user_id, start, end)
        items: list[LedgerTransactionRead] = []
        expense = 0
        income = 0
        for row in rows:
            enriched = await self._enrich_txn(user_id, row)
            items.append(enriched)
            if row.direction == "expense":
                expense += row.amount_cents
            else:
                income += row.amount_cents
        return LedgerDayResponse(
            date=day, expense_cents=expense, income_cents=income, items=items
        )

    async def month_summary(
        self, user_id: uuid.UUID, year: int, month: int
    ) -> LedgerMonthSummary:
        await self.ensure_book(user_id)
        pref = await PreferenceRepository(self.session).ensure(user_id)
        start, end = month_bounds(year, month, pref.timezone)
        rows = await LedgerRepository(self.session).list_between(user_id, start, end)
        expense = sum(r.amount_cents for r in rows if r.direction == "expense")
        income = sum(r.amount_cents for r in rows if r.direction == "income")
        return LedgerMonthSummary(
            year=year,
            month=month,
            expense_cents=expense,
            income_cents=income,
            balance_cents=income - expense,
        )

    async def _enrich_txn(
        self, user_id: uuid.UUID, row
    ) -> LedgerTransactionRead:
        repo = LedgerRepository(self.session)
        account = await repo.get_account(user_id, row.account_id)
        category = await repo.get_category(user_id, row.category_id)
        return self._txn_read(
            row,
            account.name if account else None,
            category.name if category else None,
            category.icon if category else None,
            category.color if category else None,
        )

    def _txn_read(
        self,
        row,
        account_name: str | None,
        category_name: str | None,
        category_icon: str | None,
        category_color: str | None,
    ) -> LedgerTransactionRead:
        base = LedgerTransactionRead.model_validate(row)
        return base.model_copy(
            update={
                "account_name": account_name,
                "category_name": category_name,
                "category_icon": category_icon,
                "category_color": category_color,
            }
        )

    async def _invalidate(self, user_id: uuid.UUID, when: datetime) -> None:
        pref = await PreferenceRepository(self.session).ensure(user_id)
        # convert to local date for cache key
        from zoneinfo import ZoneInfo

        local = when.astimezone(ZoneInfo(pref.timezone))
        await cache_delete(
            self.redis, journal_marks_key(user_id, local.year, local.month)
        )
