from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSessionDep, SettingsDep, UserDep
from app.schemas.xhs import (
    FavoriteRequest,
    FavoriteResponse,
    XhsNotePreview,
    XhsSearchResponse,
)
from app.services.favorite_service import FavoriteService
from app.services.xhs_service import XhsService

router = APIRouter(prefix="/xhs", tags=["xhs"])


def get_xhs(settings: SettingsDep) -> XhsService:
    return XhsService(settings)


@router.get("/search", response_model=XhsSearchResponse)
async def search_xhs(
    user: UserDep,
    keyword: str = Query(min_length=1, max_length=100),
    page: int = Query(default=1, ge=1, le=50),
    sort_type: str = Query(default="general", max_length=32),
    note_type: str = Query(default="普通笔记", max_length=32),
    time_filter: str = Query(default="", max_length=32),
    xhs: XhsService = Depends(get_xhs),
) -> XhsSearchResponse:
    """实时搜索小红书（仅浏览，不落库）。"""
    data = await xhs.search(keyword, page, sort_type, note_type, time_filter)
    return XhsSearchResponse.model_validate(data)


@router.get("/preview/{note_id}", response_model=XhsNotePreview)
async def preview_xhs(
    note_id: str,
    user: UserDep,
    xhs: XhsService = Depends(get_xhs),
) -> XhsNotePreview:
    """预览笔记详情：正文 + 全部图片（不落库）。"""
    data = await xhs.preview(note_id)
    return XhsNotePreview.model_validate(data)


@router.post("/favorites", response_model=FavoriteResponse)
async def favorite_xhs(
    body: FavoriteRequest,
    user: UserDep,
    session: DbSessionDep,
    xhs: XhsService = Depends(get_xhs),
) -> FavoriteResponse:
    """收藏转换：转存为统一收藏库条目。"""
    service = FavoriteService(session, xhs)
    kind = body.resolved_kind()
    results = []
    for item in body.items:
        result = await service.favorite(
            user.id,
            kind,
            item.note_id,
            item.image_indices,
            tags=body.tags,
        )
        results.append(result)
    return FavoriteResponse(kind=kind, module=kind if kind in ("recipe", "crochet") else None, results=results)
