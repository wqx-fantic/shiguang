from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class JournalTypeFilter(BaseModel):
    id: str
    label: str
    icon: str
    enabled: bool


class JournalCustomType(BaseModel):
    """用户自定义记万物类型（MVP：纯笔记模板）。"""

    id: str = Field(min_length=3, max_length=32)
    label: str = Field(min_length=1, max_length=40)
    icon: str = Field(min_length=1, max_length=40)
    color: str = Field(default="#5B8A72", min_length=4, max_length=16)
    enabled: bool = True
    template: Literal["note"] = "note"


class PreferencesRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    bottom_tab_ids: list[str]
    journal_type_filters: list[JournalTypeFilter]
    journal_custom_types: list[JournalCustomType] = Field(default_factory=list)
    water_goal_ml: int
    timezone: str


class UpdateBottomTabs(BaseModel):
    bottom_tab_ids: list[str] = Field(min_length=3, max_length=5)


class UpdateJournalTypes(BaseModel):
    journal_type_filters: list[JournalTypeFilter]


class UpdateJournalCustomTypes(BaseModel):
    journal_custom_types: list[JournalCustomType] = Field(max_length=40)


class UpdateWaterGoal(BaseModel):
    water_goal_ml: int = Field(ge=500, le=8000)
