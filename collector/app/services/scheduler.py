from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import AppError
from app.models import CollectSchedule
from app.schemas.schedule import ScheduleCreateRequest, ScheduleTriggerResponse
from app.services.task_service import TaskService
from app.services.worker import TaskWorker

logger = logging.getLogger(__name__)


class ScheduleService:
    """定时采集计划的 CRUD 与手动触发。"""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        worker: TaskWorker,
    ) -> None:
        self.session_factory = session_factory
        self.worker = worker

    async def create(self, body: ScheduleCreateRequest) -> CollectSchedule:
        async with self.session_factory() as session:
            schedule = CollectSchedule(
                keyword=body.keyword,
                sort_type=body.sort_type,
                note_type=body.note_type,
                time_filter=body.time_filter,
                max_pages=body.max_pages,
                download_images=body.download_images,
                interval_minutes=body.interval_minutes,
                enabled=body.enabled,
            )
            session.add(schedule)
            await session.commit()
            await session.refresh(schedule)
            return schedule

    async def list(self) -> list[CollectSchedule]:
        async with self.session_factory() as session:
            stmt = select(CollectSchedule).order_by(CollectSchedule.created_at.desc())
            return list((await session.scalars(stmt)).all())

    async def delete(self, schedule_id: uuid.UUID) -> None:
        async with self.session_factory() as session:
            schedule = await session.get(CollectSchedule, schedule_id)
            if schedule is None:
                raise AppError("SCHEDULE_NOT_FOUND", "定时计划不存在", status=404)
            await session.delete(schedule)
            await session.commit()

    async def trigger(self, schedule_id: uuid.UUID) -> ScheduleTriggerResponse:
        async with self.session_factory() as session:
            schedule = await session.get(CollectSchedule, schedule_id)
            if schedule is None:
                raise AppError("SCHEDULE_NOT_FOUND", "定时计划不存在", status=404)
        task = await TaskService(self.session_factory, self.worker).create(
            ScheduleCreateRequest(
                keyword=schedule.keyword,
                sort_type=schedule.sort_type,
                note_type=schedule.note_type,
                time_filter=schedule.time_filter,
                max_pages=schedule.max_pages,
                download_images=schedule.download_images,
                interval_minutes=schedule.interval_minutes,
                enabled=schedule.enabled,
            ),
            created_by=f"schedule:{schedule.id}",
        )
        async with self.session_factory() as session:
            schedule = await session.get(CollectSchedule, schedule_id)
            if schedule is not None:
                schedule.last_run_at = datetime.now(UTC)
                await session.commit()
        logger.info("schedule %s triggered -> task %s", schedule_id, task.id)
        return ScheduleTriggerResponse(
            triggered=True, task_id=task.id, message="已创建采集任务"
        )


class SchedulerLoop:
    """后台调度循环：周期性检查到期的定时计划并自动创建采集任务。"""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        worker: TaskWorker,
        tick_seconds: int = 30,
    ) -> None:
        self.session_factory = session_factory
        self.worker = worker
        self.tick_seconds = tick_seconds
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        if self._task is not None:
            return
        self._task = asyncio.create_task(self._loop(), name="collector-scheduler")
        logger.info("scheduler started (tick=%ss)", self.tick_seconds)

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
        logger.info("scheduler stopped")

    async def _loop(self) -> None:
        while True:
            try:
                await self._tick()
            except Exception:  # noqa: BLE001 - 调度循环兜底
                logger.exception("scheduler tick failed")
            await asyncio.sleep(self.tick_seconds)

    async def _tick(self) -> None:
        now = datetime.now(UTC)
        async with self.session_factory() as session:
            stmt = select(CollectSchedule).where(CollectSchedule.enabled.is_(True))
            schedules = list((await session.scalars(stmt)).all())
        for schedule in schedules:
            due = self._is_due(schedule, now)
            if not due:
                continue
            logger.info("schedule %s due (keyword=%s)", schedule.id, schedule.keyword)
            try:
                await self._run_schedule(schedule.id)
            except Exception:  # noqa: BLE001 - 单个计划失败不影响其他
                logger.exception("schedule %s run failed", schedule.id)

    def _is_due(self, schedule: CollectSchedule, now: datetime) -> bool:
        if schedule.last_run_at is None:
            return True
        return now - schedule.last_run_at >= timedelta(minutes=schedule.interval_minutes)

    async def _run_schedule(self, schedule_id: uuid.UUID) -> None:
        service = ScheduleService(self.session_factory, self.worker)
        try:
            await service.trigger(schedule_id)
        except AppError as exc:
            logger.warning("schedule trigger skipped: %s", exc.message)
