from __future__ import annotations

from datetime import UTC, datetime

import httpx

from app.core.errors import AppError
from app.core.logging import get_logger
from app.sources.base import (
    SearchResult,
    SourceNote,
    SourceNoteSummary,
    XHSDataSource,
    clean_note_text,
)

logger = get_logger("sources.tikhub")

SORT_MAP = {
    "general": "general",      # 综合
    "popularity_descending": "popularity_descending",
    "time_descending": "time_descending",
    "favorite_descending": "favorite_descending",
    "collect_descending": "collect_descending",
}


class TikHubAdapter(XHSDataSource):
    """商业 API 适配器（TikHub 小红书接口）。

    接口（官方 Apifox 文档 https://tikhub.apifox.cn）：
    - GET /api/v1/xiaohongshu/app_v2/search_notes
    - GET /api/v1/xiaohongshu/app_v2/get_image_note_detail?note_id=...

    注意：
    - 接口为 GET（query 参数），按量计费；小红书接口不接受免费额度，需充值。
    - 字段映射基于官方文档编写，接入时建议用真实响应核对一次；
    - 该渠道数据多来自逆向/爬虫，使用前请确认授权与合规（见 docs/小红书数据采集可行性调研.md）。
    """

    name = "tikhub"

    def __init__(self, api_key: str, base_url: str = "https://api.tikhub.io", timeout: float = 20.0):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def search_notes(
        self,
        keyword: str,
        page: int,
        sort_type: str = "general",
        note_type: str = "普通笔记",
        time_filter: str = "",
        search_id: str | None = None,
    ) -> SearchResult:
        if not self.api_key:
            raise AppError(
                "SOURCE_NOT_CONFIGURED",
                "TikHub 数据源未配置 TIKHUB_API_KEY",
                status=503,
            )
        params: dict[str, object] = {
            "keyword": keyword,
            "page": page,
            "sort": SORT_MAP.get(sort_type, "general"),
            "note_type": note_type,
            "time": time_filter or None,
        }
        if search_id:
            params["search_id"] = search_id
        try:
            resp = await self._client.get(
                "/api/v1/xiaohongshu/app_v2/search_notes",
                params=params,
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPStatusError as exc:
            body = exc.response.text[:400]
            logger.error("tikhub search failed: %s %s", exc.response.status_code, body)
            raise AppError(
                "SOURCE_ERROR",
                f"搜索接口返回 {exc.response.status_code}",
                status=502,
            ) from exc
        except httpx.HTTPError as exc:
            logger.error("tikhub search error: %s", exc)
            raise AppError("SOURCE_ERROR", "搜索接口请求失败", status=502) from exc

        # 真实响应结构：data.data.items[].note（TikHub 包装了两层）
        inner = data.get("data") or {}
        payload = inner.get("data") or {}
        raw_items = payload.get("items") or []
        notes: list[SourceNoteSummary] = []
        for raw in raw_items:
            note = raw.get("note") if isinstance(raw, dict) else None
            if not isinstance(note, dict):
                continue
            note_id = note.get("id")
            if not note_id:
                continue
            cover_url = None
            image_list = note.get("images_list") or []
            if image_list and isinstance(image_list[0], dict):
                cover_url = image_list[0].get("url")
            user = note.get("user") or {}
            notes.append(
                SourceNoteSummary(
                    note_id=str(note_id),
                    title=note.get("title") or "",
                    author_nickname=user.get("nickname"),
                    cover_url=cover_url,
                    like_count=note.get("liked_count"),
                )
            )
        next_page = inner.get("next_page")
        return SearchResult(
            notes=notes,
            total=len(notes) if not next_page else None,
            next_page_available=bool(next_page),
            search_id=inner.get("search_id"),
        )

    async def get_note_detail(self, note_id: str) -> SourceNote:
        try:
            resp = await self._client.get(
                "/api/v1/xiaohongshu/app_v2/get_image_note_detail",
                params={"note_id": note_id},
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error(
                "tikhub detail failed: %s %s",
                exc.response.status_code,
                exc.response.text[:400],
            )
            raise AppError(
                "SOURCE_ERROR",
                f"详情接口返回 {exc.response.status_code}",
                status=502,
            ) from exc
        except httpx.HTTPError as exc:
            logger.error("tikhub detail error: %s", exc)
            raise AppError("SOURCE_ERROR", "详情接口请求失败", status=502) from exc

        # 真实响应结构：data.data[0].note_list[0]
        data = resp.json()
        inner = data.get("data") or {}
        payload = inner.get("data") or []
        first = payload[0] if isinstance(payload, list) and payload else {}
        note_list = first.get("note_list") or []
        note = note_list[0] if isinstance(note_list, list) and note_list else {}
        user = note.get("user") or {}
        images = [
            img.get("url")
            for img in (note.get("images_list") or [])
            if isinstance(img, dict) and img.get("url")
        ]
        return SourceNote(
            note_id=str(note.get("id") or note_id),
            title=clean_note_text(note.get("title") or ""),
            desc=clean_note_text(note.get("desc") or ""),
            author_id=str(user.get("userid") or user.get("id") or "") or None,
            author_nickname=user.get("nickname"),
            author_avatar=user.get("image"),
            follower_count=user.get("follower_count"),
            publish_time=_parse_ts(
                note.get("time")
                or note.get("timestamp")
                or note.get("last_update_time")
            ),
            like_count=note.get("liked_count"),
            collect_count=note.get("collected_count"),
            comment_count=note.get("comments_count"),
            note_url=f"https://www.xiaohongshu.com/explore/{note_id}",
            images=images,
            raw=note,
        )

    async def download_image(self, url: str) -> bytes:
        try:
            resp = await self._client.get(url, follow_redirects=True)
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error("tikhub image failed: %s %s", exc.response.status_code, url[:120])
            raise AppError(
                "SOURCE_ERROR",
                f"图片下载失败（{exc.response.status_code}）",
                status=502,
            ) from exc
        except httpx.HTTPError as exc:
            logger.error("tikhub image error: %s", exc)
            raise AppError("SOURCE_ERROR", "图片下载失败", status=502) from exc
        return resp.content


def _parse_ts(value: object) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=UTC)
        except (ValueError, OSError):
            return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
