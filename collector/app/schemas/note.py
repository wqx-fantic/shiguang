from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.sources.base import SourceNote, SourceNoteSummary


class NoteImageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    index: int
    source_url: str
    object_key: str | None
    object_url: str | None
    width: int | None
    height: int | None


class NoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    note_id: str
    title: str
    desc: str
    author_id: str | None
    author_nickname: str | None
    publish_time: datetime | None
    like_count: int | None
    collect_count: int | None
    comment_count: int | None
    note_url: str | None
    images: list[NoteImageRead] = []


class NoteListResponse(BaseModel):
    total: int
    items: list[NoteRead]


class SearchResponse(BaseModel):
    """实时搜索结果（不落库）。"""

    keyword: str
    page: int
    total: int | None
    has_more: bool
    # 翻页会话标识，加载更多时原样回传
    search_id: str | None = None
    items: list[SourceNoteSummary]


class NoteFetchRequest(BaseModel):
    note_id: str
    # 选中收藏的图片下标；为空 = 一键收藏全部
    image_indices: list[int] | None = None


class MaterializedImage(BaseModel):
    index: int
    source_url: str
    object_key: str | None
    object_url: str | None


class NoteFetchResponse(BaseModel):
    note: SourceNote
    images: list[MaterializedImage]
