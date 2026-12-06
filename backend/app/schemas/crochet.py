from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CrochetStatus = Literal["draft", "in_progress", "completed", "archived"]


class CrochetProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    status: CrochetStatus = "in_progress"
    yarn_name: str | None = Field(default=None, max_length=80)
    color: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=2000)
    tags: list[str] = Field(default_factory=list, max_length=20)


class CrochetProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    status: CrochetStatus | None = None
    yarn_name: str | None = Field(default=None, max_length=80)
    color: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=2000)
    tags: list[str] | None = Field(default=None, max_length=20)


class CrochetImageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    object_key: str
    sort_order: int
    width: int | None
    height: int | None
    url: str | None = None


class CrochetProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    status: str
    yarn_name: str | None
    color: str | None
    note: str | None
    tags: list[str]
    cover_image_key: str | None
    cover_url: str | None = None
    # 来源溯源（小红书收藏转换时记录）
    source: dict | None = None
    updated_at: datetime


class CrochetProjectDetail(CrochetProjectRead):
    images: list[CrochetImageRead] = Field(default_factory=list)


class CrochetProjectListResponse(BaseModel):
    items: list[CrochetProjectRead]
    next_cursor: uuid.UUID | None = None


class CrochetUploadUrlRequest(BaseModel):
    content_type: Literal["image/jpeg", "image/png", "image/webp", "image/gif"] = (
        "image/jpeg"
    )
    filename: str | None = Field(default=None, max_length=255)


class CrochetUploadUrlResponse(BaseModel):
    upload_url: str
    object_key: str
    public_url: str


class CrochetImageConfirmRequest(BaseModel):
    object_key: str = Field(min_length=1, max_length=512)
    width: int | None = Field(default=None, gt=0, le=20000)
    height: int | None = Field(default=None, gt=0, le=20000)
    sort_order: int = Field(default=0, ge=0, le=1000)
