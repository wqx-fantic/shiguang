from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPkMixin


class LedgerBook(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "ledger_books"
    __table_args__ = (
        Index(
            "idx_ledger_books_user",
            "user_id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False, default="日常账本")
    currency: Mapped[str] = mapped_column(
        String(8), nullable=False, default="CNY", server_default=text("'CNY'")
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LedgerAccount(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "ledger_accounts"
    __table_args__ = (
        Index(
            "idx_ledger_accounts_book",
            "book_id",
            "sort_order",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    book_id = mapped_column(ForeignKey("ledger_books.id"), nullable=False)
    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    icon: Mapped[str] = mapped_column(String(40), nullable=False, default="account_balance_wallet")
    account_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="cash", server_default=text("'cash'")
    )
    opening_balance_cents: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default=text("0")
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )


class LedgerCategory(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "ledger_categories"
    __table_args__ = (
        Index(
            "idx_ledger_categories_book_dir",
            "book_id",
            "direction",
            "sort_order",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    book_id = mapped_column(ForeignKey("ledger_books.id"), nullable=False)
    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    icon: Mapped[str] = mapped_column(String(40), nullable=False, default="category")
    color: Mapped[str] = mapped_column(String(16), nullable=False, default="#5B8A72")
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # expense | income | both
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ledger_categories.id"), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))


class LedgerTransaction(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "ledger_transactions"
    __table_args__ = (
        Index(
            "idx_ledger_tx_user_occurred",
            "user_id",
            "occurred_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "idx_ledger_tx_book_occurred",
            "book_id",
            "occurred_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    book_id = mapped_column(ForeignKey("ledger_books.id"), nullable=False)
    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    account_id = mapped_column(ForeignKey("ledger_accounts.id"), nullable=False)
    category_id = mapped_column(ForeignKey("ledger_categories.id"), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # expense | income
    amount_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default="")
    meta: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
