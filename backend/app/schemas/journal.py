from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class JournalDiaryCreate(BaseModel):
    record_date: date
    # 标题可选（仅选心情即可保存），前端传空字符串
    title: str = Field(default="", max_length=200)
    mood: Literal["great", "good", "neutral", "low", "bad"] | None = None
    content: str | None = Field(default=None, max_length=10000)
    recorded_at: datetime | None = None


class JournalCustomCreate(BaseModel):
    """自定义类型纯笔记记录。"""

    record_date: date
    type_id: str = Field(min_length=3, max_length=32)
    title: str = Field(default="", max_length=200)
    content: str | None = Field(default=None, max_length=10000)
    recorded_at: datetime | None = None


class JournalBodyUpsert(BaseModel):
    period: bool = False
    period_start: bool = False
    intimacy: bool = False
    flow: Literal["light", "medium", "heavy"] | None = None
    pain: Literal["none", "mild", "moderate", "severe"] | None = None
    symptoms: list[str] = Field(default_factory=list, max_length=20)
    protection: bool | None = None
    intimacy_note: str | None = Field(default=None, max_length=1000)


class JournalRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    record_date: date
    title: str
    summary: str
    payload: dict
    recorded_at: datetime | None
    created_at: datetime


class JournalListItem(BaseModel):
    id: str
    kind: str
    date: date
    title: str
    summary: str
    time_label: str
    source_id: uuid.UUID
    route: str | None = None
    display_group: str


class JournalGroup(BaseModel):
    kind: str
    label: str
    icon: str
    items: list[JournalListItem]


class JournalDayResponse(BaseModel):
    date: date
    groups: list[JournalGroup]


class JournalCalendarDay(BaseModel):
    """日历上某一天存在的记录类型（用于 iOS 风格彩色类型条）。"""

    date: date
    kinds: list[str]


class JournalCalendarResponse(BaseModel):
    year: int
    month: int
    marked_dates: list[str]
    # 每种类型在哪些日期出现；旧缓存无此字段时兼容为空
    kind_dates: list[JournalCalendarDay] = Field(default_factory=list)


class JournalBodyUpsertResponse(BaseModel):
    records: list[JournalRecordRead]
