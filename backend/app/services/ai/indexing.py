from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import Collection, CrochetProject, JournalRecord, Recipe, Todo
from app.services.ai.tokenize import tokenize
from app.services.ai.tools.base import SENSITIVE_JOURNAL_KINDS

logger = logging.getLogger(__name__)

# 一次补齐扫描每张表处理的行数上限，避免小内存机器上一口气拉太多
SWEEP_BATCH = 200


def _flatten(value: Any, out: list[str], depth: int = 0) -> None:
    """把 JSONB 里的字符串抽平成待分词文本，忽略键名和数字。"""
    if depth > 4:
        return
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, list):
        for item in value:
            _flatten(item, out, depth + 1)
    elif isinstance(value, dict):
        for item in value.values():
            _flatten(item, out, depth + 1)


def journal_search_source(record: JournalRecord) -> str:
    if record.kind in SENSITIVE_JOURNAL_KINDS:
        return ""
    parts = [record.title, record.summary]
    _flatten(record.payload, parts)
    return " ".join(p for p in parts if p)


def collection_search_source(item: Collection) -> str:
    parts = [item.name, item.description, item.kind]
    parts.extend(item.tags or [])
    _flatten(item.payload, parts)
    return " ".join(p for p in parts if p)


def todo_search_source(todo: Todo) -> str:
    return " ".join(p for p in (todo.title, todo.note, todo.tag) if p)


def crochet_search_source(item: CrochetProject) -> str:
    parts = [item.name, item.description, item.yarn_name, item.color, item.note, item.status]
    parts.extend(item.tags or [])
    return " ".join(p for p in parts if p)


def recipe_search_source(item: Recipe) -> str:
    parts = [item.name, item.description]
    _flatten(item.payload, parts)
    return " ".join(p for p in parts if p)


_BUILDERS = (
    (JournalRecord, journal_search_source),
    (Collection, collection_search_source),
    (CrochetProject, crochet_search_source),
    (Recipe, recipe_search_source),
    (Todo, todo_search_source),
)


async def sweep_once(session: AsyncSession) -> int:
    """把索引过期的行补齐，返回处理行数。

    判定条件是 search_synced_at 为空或早于 updated_at，所以业务侧的
    增删改完全不用关心索引——只要 updated_at 变了，这里下一轮就会追上。
    """
    total = 0
    for model, build in _BUILDERS:
        stmt = (
            select(model)
            .where(
                model.deleted_at.is_(None),
                or_(
                    model.search_synced_at.is_(None),
                    model.search_synced_at < model.updated_at,
                ),
            )
            .limit(SWEEP_BATCH)
        )
        rows = list((await session.scalars(stmt)).all())
        if not rows:
            continue
        now = datetime.now(UTC)
        for row in rows:
            row.search_text = tokenize(build(row))
            row.search_synced_at = now
        total += len(rows)
    if total:
        await session.commit()
    return total


async def sweep_until_clean(session: AsyncSession, *, max_batches: int = 50) -> int:
    total = 0
    for _ in range(max_batches):
        processed = await sweep_once(session)
        total += processed
        if processed == 0:
            break
    return total


async def run_sweeper(
    session_factory: async_sessionmaker[AsyncSession], *, interval_seconds: float = 60.0
) -> None:
    """后台补齐循环。

    刻意做成轮询而不是在各业务 service 里插钩子：钩子要改 4 条写路径，
    任何一处漏掉就是静默的检索缺失，而轮询的最坏情况只是延迟一分钟可搜。
    """
    import asyncio

    while True:
        try:
            async with session_factory() as session:
                processed = await sweep_until_clean(session)
            if processed:
                logger.info("检索索引补齐 %s 行", processed)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("检索索引补齐失败，下一轮重试")
        await asyncio.sleep(interval_seconds)
