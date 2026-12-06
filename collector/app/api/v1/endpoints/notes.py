from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api.deps import (
    get_cache_service,
    get_cost_log_service,
    get_session_factory,
    get_source,
    get_storage,
    require_api_key,
)
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.models import Note, NoteImage, NoteSnapshot
from app.schemas.note import (
    NoteFetchRequest,
    NoteFetchResponse,
    NoteImageRead,
    NoteListResponse,
    NoteRead,
)
from app.services.cost_service import CacheService, CostLogService
from app.services.materialize_service import MaterializeService
from app.services.storage import StorageService
from app.sources.base import SourceNote, XHSDataSource

router = APIRouter(prefix="/notes", tags=["notes"], dependencies=[Depends(require_api_key)])


@router.get("", response_model=NoteListResponse)
async def list_notes(
    task_id: uuid.UUID | None = Query(default=None),
    keyword: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session_factory: async_sessionmaker = Depends(get_session_factory),
) -> NoteListResponse:
    async with session_factory() as session:
        stmt = select(Note)
        count_stmt = select(func.count()).select_from(Note)
        if task_id is not None:
            stmt = stmt.where(Note.task_id == task_id)
            count_stmt = count_stmt.where(Note.task_id == task_id)
        if keyword:
            like = f"%{keyword}%"
            stmt = stmt.where(Note.title.ilike(like) | Note.desc.ilike(like))
            count_stmt = count_stmt.where(Note.title.ilike(like) | Note.desc.ilike(like))
        total = (await session.execute(count_stmt)).scalar_one()
        rows = (
            await session.execute(
                stmt.order_by(Note.created_at.desc()).limit(limit).offset(offset)
            )
        ).scalars().all()

        note_ids = [n.note_id for n in rows]
        images: dict[str, list[NoteImageRead]] = {}
        if note_ids:
            img_rows = (
                await session.execute(
                    select(NoteImage)
                    .where(NoteImage.note_id.in_(note_ids))
                    .order_by(NoteImage.index)
                )
            ).scalars().all()
            for img in img_rows:
                images.setdefault(img.note_id, []).append(
                    NoteImageRead(
                        index=img.index,
                        source_url=img.source_url,
                        object_key=img.object_key,
                        object_url=img.object_url,
                        width=img.width,
                        height=img.height,
                    )
                )

        items = [
            NoteRead(
                note_id=n.note_id,
                title=n.title,
                desc=n.desc,
                author_id=n.author_id,
                author_nickname=n.author_nickname,
                publish_time=n.publish_time,
                like_count=n.like_count,
                collect_count=n.collect_count,
                comment_count=n.comment_count,
                note_url=n.note_url,
                images=images.get(n.note_id, []),
            )
            for n in rows
        ]
        return NoteListResponse(total=total, items=items)


@router.get("/preview/{note_id}", response_model=SourceNote)
async def preview_note(
    note_id: str,
    source: XHSDataSource = Depends(get_source),
    cache: CacheService = Depends(get_cache_service),
    cost: CostLogService = Depends(get_cost_log_service),
    settings: Settings = Depends(get_settings),
) -> SourceNote:
    """实时预览笔记详情（不落库）：返回正文与全部图片 URL。

    按笔记 ID 缓存（TTL 可配），重复预览同一篇不产生 TikHub 费用。
    """
    cache_key = f"preview:{source.name}:{note_id}"
    cached = await cache.get(cache_key)
    if cached is not None:
        await cost.log("preview", note_id, 0, cache_hit=True)
        return SourceNote.model_validate(cached)
    note = await source.get_note_detail(note_id)
    await cache.set(cache_key, note.model_dump(mode="json"), settings.preview_cache_ttl)
    await cost.log("preview", note_id, 1, cache_hit=False)
    return note


@router.post("/fetch", response_model=NoteFetchResponse)
async def fetch_note(
    body: NoteFetchRequest,
    session_factory: async_sessionmaker = Depends(get_session_factory),
    source: XHSDataSource = Depends(get_source),
    storage: StorageService = Depends(get_storage),
    cache: CacheService = Depends(get_cache_service),
    cost: CostLogService = Depends(get_cost_log_service),
    settings: Settings = Depends(get_settings),
) -> NoteFetchResponse:
    """收藏转存：拉详情 → 下载选中图片到对象存储 → 落库 note/images。

    - image_indices 为空 = 一键收藏全部图片；
    - 传入部分下标 = 只收藏选中的图片；
    - 详情优先复用预览缓存（preview 已拉取过则不重复调用来源接口，省时省钱）。
    """
    note: SourceNote | None = None
    cache_key = f"preview:{source.name}:{body.note_id}"
    cached = await cache.get(cache_key)
    if cached is not None:
        note = SourceNote.model_validate(cached)
    if note is None:
        note = await source.get_note_detail(body.note_id)
        await cache.set(cache_key, note.model_dump(mode="json"), settings.preview_cache_ttl)

    service = MaterializeService(
        session_factory=session_factory,
        source=source,
        storage=storage,
        download_images=True,
    )
    result = await service.fetch_from_note(body.note_id, body.image_indices, note)
    await cost.log("fetch", body.note_id, 1, cache_hit=cached is not None)
    return NoteFetchResponse.model_validate(result)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    note_id: str,
    session_factory: async_sessionmaker = Depends(get_session_factory),
) -> None:
    """按合规要求删除单条笔记（含图片元数据与互动快照）。"""
    async with session_factory() as session:
        note = (
            await session.execute(select(Note).where(Note.note_id == note_id))
        ).scalar_one_or_none()
        if note is None:
            raise AppError("NOTE_NOT_FOUND", "笔记不存在", status=404)
        await session.execute(delete(NoteImage).where(NoteImage.note_id == note_id))
        await session.execute(delete(NoteSnapshot).where(NoteSnapshot.note_id == note_id))
        await session.delete(note)
        await session.commit()
