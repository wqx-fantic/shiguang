from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TodoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    due_date: date
    note: str = Field(default="", max_length=500)
    priority: Literal["high", "normal"] = "normal"
    tag: str = Field(default="", max_length=64)


class TodoUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    done: bool | None = None
    due_date: date | None = None
    note: str | None = Field(default=None, max_length=500)
    priority: Literal["high", "normal"] | None = None
    tag: str | None = Field(default=None, max_length=64)


class TodoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    done: bool
    due_date: date
    note: str
    priority: str
    tag: str
    created_at: datetime


class TodoPendingCount(BaseModel):
    pending_count: int
