from __future__ import annotations

import uuid
from datetime import date

from pydantic import BaseModel


class WaterSummary(BaseModel):
    goal_ml: int
    total_ml: int
    percent: float


class TodoSummaryItem(BaseModel):
    id: uuid.UUID
    title: str
    priority: str
    due: date


class TodoSummary(BaseModel):
    pending_count: int
    today_items: list[TodoSummaryItem]


class ActiveProjectSummary(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    cover_url: str | None = None


class HomeSummaryResponse(BaseModel):
    date: date
    water: WaterSummary
    todos: TodoSummary
    crochet: ActiveProjectSummary | None = None
