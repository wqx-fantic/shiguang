from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class WaterEntryCreate(BaseModel):
    amount_ml: int = Field(gt=0, le=5000)
    recorded_at: datetime | None = None
    note: str = Field(default="", max_length=255)


class WaterEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount_ml: int
    recorded_at: datetime
    note: str


class WaterEntryCreated(BaseModel):
    id: uuid.UUID
    amount_ml: int
    recorded_at: datetime
    total_day_ml: int


class WaterDayResponse(BaseModel):
    date: date
    total_ml: int
    entries: list[WaterEntryRead]


class WaterWeekItem(BaseModel):
    date: date
    total_ml: int


class WaterWeekResponse(BaseModel):
    end_date: date
    items: list[WaterWeekItem]
