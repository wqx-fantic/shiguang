from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ---- 实时搜索（透传采集服务）----


class XhsSearchItem(BaseModel):
    note_id: str
    title: str = ""
    author_nickname: str | None = None
    cover_url: str | None = None
    like_count: int | None = None


class XhsSearchResponse(BaseModel):
    keyword: str
    page: int
    total: int | None
    has_more: bool
    items: list[XhsSearchItem]


# ---- 预览 ----


class XhsNotePreview(BaseModel):
    note_id: str
    title: str = ""
    desc: str = ""
    author_id: str | None = None
    author_nickname: str | None = None
    author_avatar: str | None = None
    follower_count: int | None = None
    publish_time: datetime | None = None
    like_count: int | None = None
    collect_count: int | None = None
    comment_count: int | None = None
    note_url: str | None = None
    images: list[str] = []


# ---- 收藏转换 ----


class FavoriteItemRequest(BaseModel):
    note_id: str = Field(min_length=1, max_length=128)
    image_indices: list[int] | None = None


class FavoriteRequest(BaseModel):
    kind: Literal["recipe", "crochet", "note"] | None = None
    module: Literal["recipe", "crochet"] | None = None
    tags: list[str] = Field(default_factory=list, max_length=20)
    items: list[FavoriteItemRequest] = Field(min_length=1, max_length=20)

    def resolved_kind(self) -> str:
        return self.kind or self.module or "note"


class FavoriteResult(BaseModel):
    kind: str
    id: uuid.UUID
    created: bool


class FavoriteResponse(BaseModel):
    kind: str
    module: str | None = None
    results: list[FavoriteResult]
