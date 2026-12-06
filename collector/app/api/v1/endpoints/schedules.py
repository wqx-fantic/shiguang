from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import get_session_factory, get_worker, require_api_key
from app.schemas.schedule import (
    ScheduleCreateRequest,
    ScheduleRead,
    ScheduleTriggerResponse,
)
from app.services.scheduler import ScheduleService
from app.services.worker import TaskWorker
from sqlalchemy.ext.asyncio import async_sessionmaker

router = APIRouter(
    prefix="/schedules", tags=["schedules"], dependencies=[Depends(require_api_key)]
)


def _service(
    session_factory: async_sessionmaker = Depends(get_session_factory),
    worker: TaskWorker = Depends(get_worker),
) -> ScheduleService:
    return ScheduleService(session_factory, worker)


@router.post("", response_model=ScheduleRead, status_code=status.HTTP_201_CREATED)
async def create_schedule(
    body: ScheduleCreateRequest,
    service: ScheduleService = Depends(_service),
) -> ScheduleRead:
    schedule = await service.create(body)
    return ScheduleRead.model_validate(schedule)


@router.get("", response_model=list[ScheduleRead])
async def list_schedules(
    service: ScheduleService = Depends(_service),
) -> list[ScheduleRead]:
    return [ScheduleRead.model_validate(s) for s in await service.list()]


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schedule(
    schedule_id: uuid.UUID,
    service: ScheduleService = Depends(_service),
) -> None:
    await service.delete(schedule_id)


@router.post("/{schedule_id}/trigger", response_model=ScheduleTriggerResponse)
async def trigger_schedule(
    schedule_id: uuid.UUID,
    service: ScheduleService = Depends(_service),
) -> ScheduleTriggerResponse:
    """立即触发一次（不受间隔限制，手动增量）。"""
    return await service.trigger(schedule_id)
