from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class UserPreference(Base, TimestampMixin):
    __tablename__ = "user_preferences"

    user_id = mapped_column(ForeignKey("users.id"), primary_key=True)
    bottom_tab_ids: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: ["home", "journal", "inspiration"],
        server_default=text("'[\"home\",\"journal\",\"inspiration\"]'::jsonb"),
    )
    journal_type_filters: Mapped[list[dict]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    journal_custom_types: Mapped[list[dict]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    water_goal_ml: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2000, server_default=text("2000")
    )
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default="Asia/Shanghai", server_default=text("'Asia/Shanghai'")
    )

    user = relationship("User", back_populates="preference")
