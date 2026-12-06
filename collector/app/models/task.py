from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin

TASK_STATUS_QUEUED = "queued"
TASK_STATUS_RUNNING = "running"
TASK_STATUS_COMPLETED = "completed"
TASK_STATUS_FAILED = "failed"
TASK_STATUS_CANCELLED = "cancelled"

TASK_STATUSES = {
    TASK_STATUS_QUEUED,
    TASK_STATUS_RUNNING,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_FAILED,
    TASK_STATUS_CANCELLED,
}


class CollectTask(Base, IdMixin, TimestampMixin):
    """采集任务与调度配置。"""

    __tablename__ = "collect_task"

    keyword: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    sort_type: Mapped[str] = mapped_column(String(32), nullable=False, default="general")
    note_type: Mapped[str] = mapped_column(String(32), nullable=False, default="普通笔记")
    time_filter: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    max_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    download_images: Mapped[bool] = mapped_column(nullable=False, default=True)
    callback_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=TASK_STATUS_QUEUED, index=True
    )
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_found: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # 任务溯源（内部调用方标识，便于审计）
    created_by: Mapped[str | None] = mapped_column(String(128), nullable=True)


class SyncLog(Base, IdMixin):
    """采集日志：每页一条。"""

    __tablename__ = "sync_log"

    task_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("collect_task.id", ondelete="CASCADE"), nullable=False, index=True
    )
    page: Mapped[int] = mapped_column(Integer, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    fetched_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
