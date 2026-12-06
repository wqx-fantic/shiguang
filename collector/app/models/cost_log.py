from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin


class ApiCallLog(Base, IdMixin):
    """TikHub API 调用费用日志（估算）。

    - action: search | preview | fetch（图片下载走 CDN 不计费）
    - tikhub_calls: 本次操作实际调用 TikHub 计费接口的次数
    - est_cost_usd: 估算费用 = tikhub_calls × 单价（配置 COLLECTOR_COST_PER_CALL）
    - target: 搜索关键词 或 笔记 ID
    - cache_hit: 是否命中缓存（命中则不产生 TikHub 调用与费用）
    """

    __tablename__ = "api_call_log"

    action: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    target: Mapped[str | None] = mapped_column(String(200), nullable=True)
    tikhub_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    est_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cache_hit: Mapped[bool] = mapped_column(nullable=False, default=False)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()"), index=True
    )


class XhsCacheEntry(Base, IdMixin):
    """小红书搜索/预览结果缓存（DB 缓存，跨进程共享）。

    cache_key 唯一：search:{keyword}:{page}:{sort} / preview:{note_id}
    payload: 标准化 JSON 结果
    """

    __tablename__ = "xhs_cache"

    cache_key: Mapped[str] = mapped_column(String(200), nullable=False, unique=True, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
