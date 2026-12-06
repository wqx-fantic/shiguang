from __future__ import annotations

from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import SearchableMixin, TimestampMixin, UUIDPkMixin


class Collection(Base, UUIDPkMixin, TimestampMixin, SearchableMixin):
    """统一收藏：钩织 / 菜谱 / 其它笔记。

    - kind: crochet | recipe | note
    - tags: 用户标签
    - status: 钩织沿用 draft/in_progress/completed/archived；其它默认 saved
    - images: [{index, object_key, url, source_url, width, height}]
    - payload: 领域扩展（纱线/食材步骤等）
    - source: 来源溯源
    """

    __tablename__ = "collections"
    __table_args__ = (
        Index(
            "idx_collections_user_kind_updated",
            "user_id",
            "kind",
            "updated_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "idx_collections_user_status",
            "user_id",
            "status",
            "updated_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default="note", server_default="note")
    status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    tags: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    cover_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    cover_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    images: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    payload: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    source: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
