from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin


class CollectSchedule(Base, IdMixin, TimestampMixin):
    """定时增量采集计划：按 interval_minutes 周期性自动创建采集任务。"""

    __tablename__ = "collect_schedule"

    keyword: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    sort_type: Mapped[str] = mapped_column(String(32), nullable=False, default="general")
    note_type: Mapped[str] = mapped_column(String(32), nullable=False, default="普通笔记")
    time_filter: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    max_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    download_images: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # 两次执行的最小间隔（分钟）
    interval_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=1440)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
