from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CollectionKind = Literal["crochet", "recipe", "note"]
CollectionStatus = Literal["draft", "in_progress", "completed", "archived", "saved"]


class CollectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=10000)
    kind: CollectionKind = "note"
    status: CollectionStatus | None = None
    tags: list[str] = Field(default_factory=list, max_length=20)
    payload: dict[str, Any] = Field(default_factory=dict)


class CollectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    kind: CollectionKind | None = None
    status: CollectionStatus | None = None
    tags: list[str] | None = Field(default=None, max_length=20)
    payload: dict[str, Any] | None = None
    cover_url: str | None = None
    cover_key: str | None = None


class CollectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    kind: str
    status: str | None
    tags: list[str] = Field(default_factory=list)
    cover_key: str | None = None
    cover_url: str | None = None
    images: list[dict[str, Any]] = Field(default_factory=list)
    payload: dict[str, Any] = Field(default_factory=dict)
    source: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class CollectionListResponse(BaseModel):
    items: list[CollectionRead]
    next_cursor: uuid.UUID | None = None


class CollectionUploadUrlRequest(BaseModel):
    content_type: Literal["image/jpeg", "image/png", "image/webp", "image/gif"] = "image/jpeg"
    filename: str | None = Field(default=None, max_length=255)


class CollectionUploadUrlResponse(BaseModel):
    upload_url: str
    object_key: str
    public_url: str


class CollectionImageConfirmRequest(BaseModel):
    object_key: str = Field(min_length=1, max_length=512)
    width: int | None = Field(default=None, gt=0, le=20000)
    height: int | None = Field(default=None, gt=0, le=20000)
    sort_order: int = Field(default=0, ge=0, le=1000)
