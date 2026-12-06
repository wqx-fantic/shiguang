from __future__ import annotations

from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import SearchableMixin, TimestampMixin, UUIDPkMixin


class Todo(Base, UUIDPkMixin, TimestampMixin, SearchableMixin):
    __tablename__ = "todos"
    __table_args__ = (
        Index(
            "idx_todos_user_due",
            "user_id",
            "due_date",
            "done",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    done: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default="")
    priority: Mapped[str] = mapped_column(
        String(16), nullable=False, default="normal", server_default=text("'normal'")
    )
    tag: Mapped[str] = mapped_column(String(64), nullable=False, default="", server_default="")
