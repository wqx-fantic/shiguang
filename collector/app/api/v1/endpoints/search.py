from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import (
    get_cache_service,
    get_cost_log_service,
    get_session_factory,
    get_source,
    require_api_key,
)
from app.core.config import Settings, get_settings
from app.schemas.note import SearchResponse
from app.services.cost_service import CacheService, CostLogService
from app.sources.base import SearchResult, SourceNoteSummary, XHSDataSource
from sqlalchemy.ext.asyncio import async_sessionmaker

router = APIRouter(prefix="/search", tags=["search"], dependencies=[Depends(require_api_key)])


@router.get("", response_model=SearchResponse)
async def search_notes(
    keyword: str = Query(min_length=1, max_length=100),
    page: int = Query(default=1, ge=1, le=50),
    sort_type: str = Query(default="general", max_length=32),
    note_type: str = Query(default="普通笔记", max_length=32),
    time_filter: str = Query(default="", max_length=32),
    search_id: str | None = Query(default=None, max_length=64),
    source: XHSDataSource = Depends(get_source),
    session_factory: async_sessionmaker = Depends(get_session_factory),
    cache: CacheService = Depends(get_cache_service),
    cost: CostLogService = Depends(get_cost_log_service),
    settings: Settings = Depends(get_settings),
) -> SearchResponse:
    """实时搜索（仅浏览，不落库）；收藏时才调用 /notes/fetch 落库。

    - 搜索结果按关键词缓存（TTL 可配），命中缓存不产生 TikHub 费用；
    - search_id 为上一页翻页会话，加载更多时原样回传。
    """
    cache_key = (
        f"search:{source.name}:{keyword}:{page}:{sort_type}:{note_type}:{time_filter or '-'}"
    )
    cached = await cache.get(cache_key)
    if cached is not None:
        await cost.log("search", keyword, 0, cache_hit=True)
        return SearchResponse.model_validate(cached)

    result: SearchResult = await source.search_notes(
        keyword=keyword,
        page=page,
        sort_type=sort_type,
        note_type=note_type,
        time_filter=time_filter,
        search_id=search_id,
    )
    response = SearchResponse(
        keyword=keyword,
        page=page,
        total=result.total,
        has_more=result.next_page_available,
        search_id=result.search_id,
        items=[SourceNoteSummary.model_validate(item) for item in result.notes],
    )
    # 缓存结果（含 search_id，翻页仍可用）
    await cache.set(cache_key, response.model_dump(mode="json"), settings.search_cache_ttl)
    await cost.log("search", keyword, 1, cache_hit=False)
    return response
