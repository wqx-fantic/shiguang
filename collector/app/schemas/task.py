from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TaskCreateRequest(BaseModel):
    keyword: str = Field(min_length=1, max_length=100)
    sort_type: str = Field(default="general", max_length=32)
    note_type: str = Field(default="普通笔记", max_length=32)
    time_filter: str = Field(default="", max_length=32)
    max_pages: int = Field(default=1, ge=1, le=20)
    download_images: bool = True
    callback_url: str | None = Field(default=None, max_length=512)


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    keyword: str
    sort_type: str
    note_type: str
    time_filter: str
    max_pages: int
    download_images: bool
    callback_url: str | None
    status: str
    progress: int
    total_found: int | None
    error: str | None
    created_by: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
