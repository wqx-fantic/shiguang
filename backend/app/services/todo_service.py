from __future__ import annotations

import uuid
from datetime import date

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache_delete, home_summary_key, journal_marks_key
from app.core.config import Settings
from app.core.errors import AppError
from app.repositories import TodoRepository
from app.schemas.todo import TodoCreate, TodoPendingCount, TodoRead, TodoUpdate


class TodoService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    async def list(
        self,
        user_id: uuid.UUID,
        due_date: date | None,
        done: bool | None,
    ) -> list[TodoRead]:
        rows = await TodoRepository(self.session).list(user_id, due_date, done)
        return [TodoRead.model_validate(row) for row in rows]

    async def pending_count(self, user_id: uuid.UUID) -> TodoPendingCount:
        count = await TodoRepository(self.session).count_pending(user_id)
        return TodoPendingCount(pending_count=count)

    async def create(self, user_id: uuid.UUID, body: TodoCreate) -> TodoRead:
        todo = await TodoRepository(self.session).create(
            user_id,
            body.title.strip(),
            body.due_date,
            body.note,
            body.priority,
            body.tag,
        )
        await self._invalidate(user_id, body.due_date)
        return TodoRead.model_validate(todo)

    async def update(
        self, user_id: uuid.UUID, todo_id: uuid.UUID, body: TodoUpdate
    ) -> TodoRead:
        todo = await TodoRepository(self.session).get_for_user(user_id, todo_id)
        if todo is None:
            raise AppError("TODO_NOT_FOUND", "待办不存在", status=404)
        changes = body.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(todo, field, value)
        await self._invalidate(user_id, todo.due_date)
        return TodoRead.model_validate(todo)

    async def remove(self, user_id: uuid.UUID, todo_id: uuid.UUID) -> None:
        todo = await TodoRepository(self.session).get_for_user(user_id, todo_id)
        if todo is None:
            raise AppError("TODO_NOT_FOUND", "待办不存在", status=404)
        due_date = todo.due_date
        await TodoRepository(self.session).soft_delete(todo)
        await self._invalidate(user_id, due_date)

    async def _invalidate(self, user_id: uuid.UUID, day: date) -> None:
        await cache_delete(
            self.redis,
            home_summary_key(user_id, day),
            journal_marks_key(user_id, day.year, day.month),
        )
