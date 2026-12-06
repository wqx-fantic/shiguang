from __future__ import annotations

import asyncio
import uuid

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.logging import get_logger
from app.services.collect_service import CollectService

logger = get_logger("services.worker")


class TaskWorker:
    """进程内 asyncio 任务队列 + 后台消费者。

    PoC 阶段使用内存队列（单进程即开即用）；如需跨进程/重启恢复，
    可将 enqueue/取任务替换为 Redis Stream / Celery 等（任务表状态不受影响）。
    """

    def __init__(self, collect_service: CollectService, concurrency: int = 1) -> None:
        self.collect_service = collect_service
        self.concurrency = max(1, concurrency)
        self._queue: asyncio.Queue[uuid.UUID] = asyncio.Queue()
        self._consumers: list[asyncio.Task] = []
        self._running = False

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._consumers = [
            asyncio.create_task(self._consume(), name=f"collector-worker-{i}")
            for i in range(self.concurrency)
        ]
        logger.info("worker started, concurrency=%d", self.concurrency)

    async def stop(self) -> None:
        self._running = False
        for task in self._consumers:
            task.cancel()
        if self._consumers:
            await asyncio.gather(*self._consumers, return_exceptions=True)
        self._consumers = []
        logger.info("worker stopped")

    def enqueue(self, task_id: uuid.UUID) -> None:
        self._queue.put_nowait(task_id)

    async def _consume(self) -> None:
        while self._running:
            task_id = await self._queue.get()
            try:
                await self.collect_service.run_task(task_id)
            except Exception:  # noqa: BLE001 - worker 兜底，避免消费者退出
                logger.exception("worker: unexpected error for task %s", task_id)
            finally:
                self._queue.task_done()
