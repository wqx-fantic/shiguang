from __future__ import annotations

import logging

import httpx

from app.core.config import Settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)


class XhsService:
    """采集服务（collector/）内部 HTTP 客户端：实时搜索 / 预览 / 收藏转存。"""

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.collector.base_url.rstrip("/")
        self.api_key = settings.collector.api_key
        self.timeout = settings.collector.timeout_seconds
        self._client: httpx.AsyncClient | None = None

    def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers={"X-API-Key": self.api_key},
                timeout=self.timeout,
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def search(
        self,
        keyword: str,
        page: int = 1,
        sort_type: str = "general",
        note_type: str = "普通笔记",
        time_filter: str = "",
    ) -> dict:
        client = self._ensure_client()
        try:
            resp = await client.get(
                f"{self.base_url}/search",
                params={
                    "keyword": keyword,
                    "page": page,
                    "sort_type": sort_type,
                    "note_type": note_type,
                    "time_filter": time_filter,
                },
            )
        except httpx.HTTPError as exc:
            logger.error("xhs search network error: %s", exc)
            raise AppError("COLLECTOR_UNREACHABLE", "采集服务不可用，请稍后重试", status=502) from exc
        return self._parse(resp, "搜索失败")

    async def preview(self, note_id: str) -> dict:
        client = self._ensure_client()
        try:
            resp = await client.get(f"{self.base_url}/notes/preview/{note_id}")
        except httpx.HTTPError as exc:
            logger.error("xhs preview network error: %s", exc)
            raise AppError("COLLECTOR_UNREACHABLE", "采集服务不可用，请稍后重试", status=502) from exc
        return self._parse(resp, "预览失败")

    async def fetch(self, note_id: str, image_indices: list[int] | None = None) -> dict:
        client = self._ensure_client()
        try:
            resp = await client.post(
                f"{self.base_url}/notes/fetch",
                json={"note_id": note_id, "image_indices": image_indices},
            )
        except httpx.HTTPError as exc:
            logger.error("xhs fetch network error: %s", exc)
            raise AppError("COLLECTOR_UNREACHABLE", "采集服务不可用，请稍后重试", status=502) from exc
        return self._parse(resp, "素材拉取失败")

    def _parse(self, resp: httpx.Response, fallback_msg: str) -> dict:
        try:
            payload = resp.json()
        except ValueError:
            payload = {}
        if resp.status_code >= 400:
            message = (
                payload.get("message")
                or payload.get("detail")
                or f"{fallback_msg}（{resp.status_code}）"
            )
            raise AppError("COLLECTOR_ERROR", message, status=502)
        return payload
