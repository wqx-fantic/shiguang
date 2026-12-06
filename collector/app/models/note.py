from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin


class Author(Base, IdMixin, TimestampMixin):
    __tablename__ = "author"

    author_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    nickname: Mapped[str | None] = mapped_column(String(128), nullable=True)
    avatar: Mapped[str | None] = mapped_column(String(512), nullable=True)
    follower_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class Note(Base, IdMixin, TimestampMixin):
    """笔记主体数据；note_id 为平台唯一业务键。"""

    __tablename__ = "note"

    note_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("collect_task.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    desc: Mapped[str] = mapped_column(Text, nullable=False, default="")
    author_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    author_nickname: Mapped[str | None] = mapped_column(String(128), nullable=True)
    publish_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    like_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    collect_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    comment_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    note_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # 平台原始 JSON（保留溯源，可追溯/删除）
    raw_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (
        Index("idx_note_task", "task_id"),
        Index("idx_note_keyword_publish", "publish_time"),
    )


class NoteImage(Base, IdMixin):
    __tablename__ = "note_image"
    __table_args__ = (UniqueConstraint("note_id", "index", name="uq_note_image_note_index"),)

    note_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    # 转存到对象存储后的 key（未转存时为 NULL）
    object_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    object_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)


class NoteSnapshot(Base, IdMixin):
    """互动数据历史快照：每次采集追加一条。"""

    __tablename__ = "note_snapshot"

    note_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    like_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    collect_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    comment_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
