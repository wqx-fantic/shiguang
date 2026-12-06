from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.logging import get_logger
from app.models import Author, CollectTask, Note, NoteImage, NoteSnapshot, SyncLog
from app.models.task import (
    TASK_STATUS_CANCELLED,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_FAILED,
    TASK_STATUS_QUEUED,
    TASK_STATUS_RUNNING,
)
from app.services.storage import StorageService
from app.sources.base import XHSDataSource

logger = get_logger("services.collect")


class CollectService:
    """单任务采集流程：搜索 → 详情 → 落库（去重）→ 图片转存 → 分页日志。"""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        source: XHSDataSource,
        storage: StorageService,
        download_images: bool,
        timeout_seconds: float,
    ) -> None:
        self.session_factory = session_factory
        self.source = source
        self.storage = storage
        self.download_images = download_images
        self.timeout_seconds = timeout_seconds

    async def run_task(self, task_id: uuid.UUID) -> None:
        async with self.session_factory() as session:
            # 原子抢任务：仅 queued 状态可转 running，避免与 cancel 并发造成覆盖
            result = await session.execute(
                update(CollectTask)
                .where(
                    CollectTask.id == task_id,
                    CollectTask.status == TASK_STATUS_QUEUED,
                )
                .values(status=TASK_STATUS_RUNNING, started_at=datetime.now(UTC))
            )
            if result.rowcount == 0:
                logger.info("task %s skipped (not queued)", task_id)
                return
            await session.commit()
            task = await self._load_task(session, task_id)
            if task is None:
                return
            logger.info("task %s started: keyword=%s", task_id, task.keyword)

            try:
                collected = await self._collect(session, task)
                task.status = TASK_STATUS_COMPLETED
                task.progress = min(100, collected or 0)
                task.error = None
            except Exception as exc:  # noqa: BLE001 - worker 顶层兜底
                logger.exception("task %s failed", task_id)
                task.status = TASK_STATUS_FAILED
                task.error = str(exc)[:2000]
            finally:
                task.finished_at = datetime.now(UTC)
                try:
                    await session.commit()
                except Exception:  # noqa: BLE001 - 避免错误状态掩盖原始异常
                    await session.rollback()
                    logger.exception("task %s: commit failed", task_id)
                logger.info("task %s -> %s", task_id, task.status)

    async def _load_task(
        self, session: AsyncSession, task_id: uuid.UUID
    ) -> CollectTask | None:
        return await session.get(CollectTask, task_id)

    async def _collect(self, session: AsyncSession, task: CollectTask) -> int:
        total = 0
        max_pages = min(task.max_pages or 1, 20)
        for page in range(1, max_pages + 1):
            # 取消检查：每页之间轮询一次任务状态
            if await self._is_cancelled(session, task.id):
                logger.info("task %s cancelled at page %d", task.id, page)
                task.status = TASK_STATUS_CANCELLED
                return total

            search = await self.source.search_notes(
                keyword=task.keyword,
                page=page,
                sort_type=task.sort_type,
                note_type=task.note_type,
                time_filter=task.time_filter,
            )
            if task.total_found is None and search.total is not None:
                task.total_found = search.total

            page_errors: list[str] = []
            for summary in search.notes:
                try:
                    await self._persist_note(session, task, summary.note_id)
                    total += 1
                except Exception as exc:  # noqa: BLE001 - 单条失败不中断整任务
                    logger.warning("note %s failed: %s", summary.note_id, exc)
                    page_errors.append(str(exc)[:300])

            session.add(
                SyncLog(
                    task_id=task.id,
                    page=page,
                    fetched_count=len(search.notes),
                    error="; ".join(page_errors)[:2000] if page_errors else None,
                )
            )
            task.progress = min(100, int(page / max_pages * 100))
            await session.commit()

            if not search.next_page_available:
                break
        return total

    async def _is_cancelled(self, session: AsyncSession, task_id: uuid.UUID) -> bool:
        row = await session.execute(
            select(CollectTask.status).where(CollectTask.id == task_id)
        )
        return row.scalar() == TASK_STATUS_CANCELLED

    async def _persist_note(self, session: AsyncSession, task: CollectTask, note_id: str) -> None:
        detail = await self.source.get_note_detail(note_id)
        # 作者 upsert（按 author_id 去重）
        if detail.author_id:
            await session.execute(
                pg_insert(Author)
                .values(
                    author_id=detail.author_id,
                    nickname=detail.author_nickname,
                    avatar=detail.author_avatar,
                    follower_count=detail.follower_count,
                )
                .on_conflict_do_update(
                    index_elements=[Author.author_id],
                    set_={
                        "nickname": detail.author_nickname,
                        "avatar": detail.author_avatar,
                        "follower_count": detail.follower_count,
                    },
                )
            )
        # 笔记 upsert（按 note_id 去重，重复采集更新信息与最新互动快照）
        await session.execute(
            pg_insert(Note)
            .values(
                note_id=detail.note_id,
                task_id=task.id,
                title=detail.title,
                desc=detail.desc,
                author_id=detail.author_id,
                author_nickname=detail.author_nickname,
                publish_time=detail.publish_time,
                like_count=detail.like_count,
                collect_count=detail.collect_count,
                comment_count=detail.comment_count,
                note_url=detail.note_url,
                raw_json=detail.raw or {},
            )
            .on_conflict_do_update(
                index_elements=[Note.note_id],
                set_={
                    # task_id 表示「最近一次采集它的任务」
                    "task_id": task.id,
                    "title": detail.title,
                    "desc": detail.desc,
                    "author_id": detail.author_id,
                    "author_nickname": detail.author_nickname,
                    "publish_time": detail.publish_time,
                    "like_count": detail.like_count,
                    "collect_count": detail.collect_count,
                    "comment_count": detail.comment_count,
                    "note_url": detail.note_url,
                    "raw_json": detail.raw or {},
                },
            )
        )
        # 互动快照：每次采集追加一条（历史可追踪）
        session.add(
            NoteSnapshot(
                note_id=detail.note_id,
                like_count=detail.like_count,
                collect_count=detail.collect_count,
                comment_count=detail.comment_count,
            )
        )
        # 图片：按 (note_id, index) 去重；可选下载到对象存储
        for index, url in enumerate(detail.images):
            await self._persist_image(session, task, detail.note_id, index, url)

    async def _persist_image(
        self, session: AsyncSession, task: CollectTask, note_id: str, index: int, source_url: str
    ) -> None:
        object_key: str | None = None
        object_url: str | None = None
        if self.download_images and self.storage.settings.enabled:
            try:
                data = await self.source.download_image(source_url)
                object_key, object_url = await self.storage.upload(
                    str(task.id), note_id, index, source_url, data
                )
            except Exception as exc:  # noqa: BLE001 - 图片失败不影响笔记落库
                logger.warning("image %s[%d] download failed: %s", note_id, index, exc)
        await session.execute(
            pg_insert(NoteImage)
            .values(
                note_id=note_id,
                index=index,
                source_url=source_url,
                object_key=object_key,
                object_url=object_url,
            )
            .on_conflict_do_update(
                index_elements=[NoteImage.note_id, NoteImage.index],
                set_={
                    "source_url": source_url,
                    "object_key": object_key,
                    "object_url": object_url,
                },
            )
        )
