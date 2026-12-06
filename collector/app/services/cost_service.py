from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.cost_log import ApiCallLog, XhsCacheEntry


class CostLogService:
    """费用日志：记录每次 TikHub 计费操作（含估算费用与缓存命中）。"""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession], cost_per_call: float) -> None:
        self.session_factory = session_factory
        self.cost_per_call = cost_per_call

    async def log(
        self,
        action: str,
        target: str | None,
        tikhub_calls: int,
        cache_hit: bool = False,
        request_id: str | None = None,
    ) -> None:
        async with self.session_factory() as session:
            session.add(
                ApiCallLog(
                    action=action,
                    target=target,
                    tikhub_calls=tikhub_calls,
                    est_cost_usd=round(tikhub_calls * self.cost_per_call, 6),
                    cache_hit=cache_hit,
                    request_id=request_id,
                )
            )
            await session.commit()

    async def list_logs(self, limit: int = 50, offset: int = 0) -> list[ApiCallLog]:
        async with self.session_factory() as session:
            stmt = (
                select(ApiCallLog)
                .order_by(ApiCallLog.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            return list((await session.scalars(stmt)).all())

    async def summary(self) -> dict:
        async with self.session_factory() as session:
            total_calls = (
                await session.execute(select(func.sum(ApiCallLog.tikhub_calls)))
            ).scalar() or 0
            total_cost = (
                await session.execute(select(func.sum(ApiCallLog.est_cost_usd)))
            ).scalar() or 0.0
            cache_hits = (
                await session.execute(
                    select(func.count()).where(ApiCallLog.cache_hit.is_(True))
                )
            ).scalar() or 0
            total_rows = (
                await session.execute(select(func.count()).select_from(ApiCallLog))
            ).scalar() or 0
        return {
            "total_operations": total_rows,
            "total_tikhub_calls": int(total_calls),
            "total_cost_usd": round(float(total_cost), 6),
            "cache_hits": int(cache_hits),
            "unit_cost_usd": self.cost_per_call,
        }


class CacheService:
    """搜索/预览结果缓存（DB 存储，跨进程共享，惰性清理过期项）。"""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def get(self, key: str) -> dict | None:
        async with self.session_factory() as session:
            row = (
                await session.execute(
                    select(XhsCacheEntry).where(XhsCacheEntry.cache_key == key)
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            if row.expires_at <= datetime.now(UTC):
                await session.delete(row)
                await session.commit()
                return None
            return row.payload

    async def set(self, key: str, payload: dict, ttl_seconds: int) -> None:
        async with self.session_factory() as session:
            row = (
                await session.execute(
                    select(XhsCacheEntry).where(XhsCacheEntry.cache_key == key)
                )
            ).scalar_one_or_none()
            expires_at = datetime.now(UTC) + timedelta(seconds=ttl_seconds)
            if row is None:
                session.add(
                    XhsCacheEntry(cache_key=key, payload=payload, expires_at=expires_at)
                )
            else:
                row.payload = payload
                row.expires_at = expires_at
            await session.commit()

    async def prune_expired(self) -> int:
        """清理过期缓存（定期/启动时调用）。"""
        async with self.session_factory() as session:
            result = await session.execute(
                delete(XhsCacheEntry).where(
                    XhsCacheEntry.expires_at <= datetime.now(UTC)
                )
            )
            await session.commit()
            return result.rowcount or 0
