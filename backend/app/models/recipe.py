from __future__ import annotations

from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import SearchableMixin, TimestampMixin, UUIDPkMixin


class Recipe(Base, UUIDPkMixin, TimestampMixin, SearchableMixin):
    """菜谱：由小红书图文收藏转换而来，或用户自建。

    - images: 收藏的图片 [{object_key, url, width, height}]
    - payload: 结构化扩展字段（食材/步骤/分类/时长等，收藏后用户可补充）
    - source: 来源溯源 {platform, note_id, note_url, author, collected_at}
    """

    __tablename__ = "recipes"
    __table_args__ = (
        Index(
            "idx_recipe_user_updated",
            "user_id",
            "updated_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    cover_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    images: Mapped[list[dict]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    payload: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    source: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
