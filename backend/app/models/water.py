from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPkMixin


class WaterEntry(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "water_entries"
    __table_args__ = (
        CheckConstraint("amount_ml > 0", name="ck_water_amount_positive"),
        Index(
            "idx_water_user_recorded",
            "user_id",
            "recorded_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    amount_ml: Mapped[int] = mapped_column(nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str] = mapped_column(String(255), nullable=False, default="", server_default="")
