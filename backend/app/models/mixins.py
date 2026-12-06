from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Computed, DateTime, Text, Uuid, func, text
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column


class UUIDPkMixin:
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SearchableMixin:
    """AI 知识库的全文检索列。

    search_text 由应用侧写入（jieba 切好的空格分隔词），search_tsv 是 Postgres
    生成列，只读。search_synced_at 落后于 updated_at 即表示索引待补齐。
    """

    search_text: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    search_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Computed 让 SQLAlchemy 知道这列由数据库维护，不要出现在 INSERT/UPDATE 里
    search_tsv: Mapped[str | None] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('simple', search_text)", persisted=True),
        nullable=True,
    )
