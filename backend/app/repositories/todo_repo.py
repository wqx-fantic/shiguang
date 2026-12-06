from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Todo


class TodoRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list(
        self,
        user_id: uuid.UUID,
        due_date: date | None = None,
        done: bool | None = None,
    ) -> list[Todo]:
        stmt = select(Todo).where(Todo.user_id == user_id, Todo.deleted_at.is_(None))
        if due_date is not None:
            stmt = stmt.where(Todo.due_date == due_date)
        if done is not None:
            stmt = stmt.where(Todo.done == done)
        stmt = stmt.order_by(Todo.done.asc(), Todo.due_date.asc(), Todo.created_at.desc())
        return list((await self.session.scalars(stmt)).all())

    async def list_due_between(
        self, user_id: uuid.UUID, start: date, end: date
    ) -> list[Todo]:
        stmt = (
            select(Todo)
            .where(
                Todo.user_id == user_id,
                Todo.due_date >= start,
                Todo.due_date <= end,
                Todo.deleted_at.is_(None),
            )
            .order_by(Todo.due_date.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def count_pending(self, user_id: uuid.UUID) -> int:
        stmt = select(Todo).where(
            Todo.user_id == user_id,
            Todo.done.is_(False),
            Todo.deleted_at.is_(None),
        )
        return len((await self.session.scalars(stmt)).all())

    async def get_for_user(self, user_id: uuid.UUID, todo_id: uuid.UUID) -> Todo | None:
        stmt = select(Todo).where(
            Todo.id == todo_id,
            Todo.user_id == user_id,
            Todo.deleted_at.is_(None),
        )
        return (await self.session.scalars(stmt)).first()

    async def create(
        self,
        user_id: uuid.UUID,
        title: str,
        due_date: date,
        note: str,
        priority: str,
        tag: str,
    ) -> Todo:
        todo = Todo(
            user_id=user_id,
            title=title,
            due_date=due_date,
            note=note,
            priority=priority,
            tag=tag,
        )
        self.session.add(todo)
        await self.session.flush()
        return todo

    async def soft_delete(self, todo: Todo) -> None:
        todo.deleted_at = datetime.now(UTC)
