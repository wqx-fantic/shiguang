from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import SearchableMixin, TimestampMixin, UUIDPkMixin


class JournalRecord(Base, UUIDPkMixin, TimestampMixin, SearchableMixin):
    __tablename__ = "journal_records"
    __table_args__ = (
        Index(
            "idx_journal_user_date",
            "user_id",
            "record_date",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "idx_journal_user_kind_date",
            "user_id",
            "kind",
            "record_date",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_journal_period_day",
            "user_id",
            "record_date",
            unique=True,
            postgresql_where=text("kind = 'period' AND deleted_at IS NULL"),
        ),
        Index(
            "uq_journal_intimacy_day",
            "user_id",
            "record_date",
            unique=True,
            postgresql_where=text("kind = 'intimacy' AND deleted_at IS NULL"),
        ),
    )

    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    record_date: Mapped[date] = mapped_column(Date, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default="")
    payload: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
