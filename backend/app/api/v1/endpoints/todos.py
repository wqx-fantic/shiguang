from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Query, status

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.todo import TodoCreate, TodoPendingCount, TodoRead, TodoUpdate
from app.services import TodoService

router = APIRouter(prefix="/todos", tags=["todos"])


@router.get("", response_model=list[TodoRead])
async def list_todos(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
    due: date | None = Query(default=None),
    done: bool | None = Query(default=None),
) -> list[TodoRead]:
    return await TodoService(session, redis, settings).list(user.id, due, done)


@router.get("/pending-count", response_model=TodoPendingCount)
async def pending_count(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> TodoPendingCount:
    return await TodoService(session, redis, settings).pending_count(user.id)


@router.post("", response_model=TodoRead, status_code=status.HTTP_201_CREATED)
async def create_todo(
    body: TodoCreate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> TodoRead:
    return await TodoService(session, redis, settings).create(user.id, body)


@router.patch("/{todo_id}", response_model=TodoRead)
async def update_todo(
    todo_id: uuid.UUID,
    body: TodoUpdate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> TodoRead:
    return await TodoService(session, redis, settings).update(user.id, todo_id, body)


@router.delete("/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_todo(
    todo_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await TodoService(session, redis, settings).remove(user.id, todo_id)
