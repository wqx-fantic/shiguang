from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import AppError
from app.core.logging import get_logger
from app.models import CollectTask
from app.models.task import (
    TASK_STATUS_CANCELLED,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_FAILED,
    TASK_STATUS_QUEUED,
    TASK_STATUS_RUNNING,
)
from app.schemas.task import TaskCreateRequest
from app.services.worker import TaskWorker

logger = get_logger("services.task")


class TaskService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        worker: TaskWorker,
    ) -> None:
        self.session_factory = session_factory
        self.worker = worker

    async def create(self, body: TaskCreateRequest, created_by: str | None = None) -> CollectTask:
        async with self.session_factory() as session:
            task = CollectTask(
                keyword=body.keyword,
                sort_type=body.sort_type,
                note_type=body.note_type,
                time_filter=body.time_filter,
                max_pages=body.max_pages,
                download_images=body.download_images,
                callback_url=body.callback_url,
                status=TASK_STATUS_QUEUED,
                created_by=created_by,
            )
            session.add(task)
            await session.commit()
            await session.refresh(task)
        self.worker.enqueue(task.id)
        logger.info("task %s queued: keyword=%s", task.id, task.keyword)
        return task

    async def get(self, task_id: uuid.UUID) -> CollectTask:
        async with self.session_factory() as session:
            task = await session.get(CollectTask, task_id)
        if task is None:
            raise AppError("TASK_NOT_FOUND", "任务不存在", status=404)
        return task

    async def cancel(self, task_id: uuid.UUID) -> CollectTask:
        async with self.session_factory() as session:
            task = await session.get(CollectTask, task_id)
            if task is None:
                raise AppError("TASK_NOT_FOUND", "任务不存在", status=404)
            if task.status in (TASK_STATUS_COMPLETED, TASK_STATUS_FAILED, TASK_STATUS_CANCELLED):
                raise AppError(
                    "TASK_FINISHED",
                    f"任务已结束（{task.status}），无法取消",
                    status=409,
                )
            task.status = TASK_STATUS_CANCELLED
            await session.commit()
            await session.refresh(task)
        return task
