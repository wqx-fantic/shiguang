from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import get_session_factory, get_worker, require_api_key
from app.schemas.task import TaskCreateRequest, TaskRead
from app.services.task_service import TaskService
from sqlalchemy.ext.asyncio import async_sessionmaker
from app.services.worker import TaskWorker

router = APIRouter(prefix="/tasks", tags=["tasks"], dependencies=[Depends(require_api_key)])


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    body: TaskCreateRequest,
    session_factory: async_sessionmaker = Depends(get_session_factory),
    worker: TaskWorker = Depends(get_worker),
) -> TaskRead:
    task = await TaskService(session_factory, worker).create(body)
    return TaskRead.model_validate(task)


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(
    task_id: uuid.UUID,
    session_factory: async_sessionmaker = Depends(get_session_factory),
    worker: TaskWorker = Depends(get_worker),
) -> TaskRead:
    task = await TaskService(session_factory, worker).get(task_id)
    return TaskRead.model_validate(task)


@router.post("/{task_id}/cancel", response_model=TaskRead)
async def cancel_task(
    task_id: uuid.UUID,
    session_factory: async_sessionmaker = Depends(get_session_factory),
    worker: TaskWorker = Depends(get_worker),
) -> TaskRead:
    task = await TaskService(session_factory, worker).cancel(task_id)
    return TaskRead.model_validate(task)
