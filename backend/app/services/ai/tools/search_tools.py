from __future__ import annotations

from typing import Any

import httpx

from app.core.errors import AppError
from app.services.ai.tools.base import (
    ToolContext,
    ToolError,
    integer_param,
    object_schema,
    registry,
    string_param,
)
from app.services.xhs_service import XhsService

DEEPSEEK_SEARCH_URL = "https://api.deepseek.com/v1/tools/search"
_PRIVATE_QUERY_WORDS = ("我的", "待办", "日记", "之前记过", "私人记录")


def _public_query(value: Any, name: str, *, max_length: int) -> str:
    query = str(value or "").strip()
    if not query:
        raise ToolError(f"{name} 不能为空")
    if len(query) > max_length:
        raise ToolError(f"{name} 不能超过 {max_length} 个字")
    if any(word in query for word in _PRIVATE_QUERY_WORDS):
        raise ToolError("公开搜索词不能包含用户的日记、待办或其他私人记录，请只保留公开主题")
    return query


@registry.register(
    "web_search",
    "搜索新闻、天气、价格、官网和其他公开网页事实。仅在服务端配置了 AI_API_KEY 时可用；"
    "只返回搜索摘要，不读取网页正文。",
    object_schema(
        {
            "query": string_param(
                "公开搜索词，不得包含用户的日记、待办等私人内容",
                minLength=1,
                maxLength=128,
            ),
            "count": integer_param("搜索条数，默认 5，最多 8", minimum=1, maximum=8),
        },
        required=["query"],
    ),
)
async def web_search(ctx: ToolContext, args: dict[str, Any]) -> list[dict[str, Any]]:
    query = _public_query(args.get("query"), "query", max_length=128)
    try:
        count = min(max(int(args.get("count") or 5), 1), 8)
    except (TypeError, ValueError) as exc:
        raise ToolError("count 必须是 1 到 8 的整数") from exc

    api_key = ctx.settings.ai.api_key.get_secret_value()
    if not api_key:
        raise ToolError("联网搜索不可用：服务端未配置 AI_API_KEY")

    body = {
        "query": query,
        "count": count,
        "ori_question": (ctx.user_message or query).strip()[:128],
        "need_content": False,
    }
    try:
        async with httpx.AsyncClient(timeout=ctx.settings.ai.request_timeout_seconds) as client:
            response = await client.post(
                DEEPSEEK_SEARCH_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                json=body,
            )
    except httpx.TimeoutException as exc:
        raise ToolError("联网搜索超时，这次没查到，请稍后再试") from exc
    except httpx.HTTPError as exc:
        raise ToolError("联网搜索暂时不可用，这次没查到") from exc

    if response.status_code in {401, 402, 429}:
        messages = {
            401: "联网搜索鉴权失败，这次没查到",
            402: "联网搜索额度不足，这次没查到",
            429: "联网搜索请求过多，这次没查到，请稍后再试",
        }
        raise ToolError(messages[response.status_code])
    if response.is_error:
        raise ToolError(f"联网搜索暂时不可用（{response.status_code}），这次没查到")

    try:
        payload = response.json()
    except ValueError as exc:
        raise ToolError("联网搜索返回了无效结果，这次没查到") from exc
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        return []

    fields = ("title", "url", "snippet", "site_name", "date")
    return [
        {field: item.get(field) for field in fields}
        for item in results[:5]
        if isinstance(item, dict)
    ]


@registry.register(
    "search_xhs",
    "实时搜索小红书笔记、种草内容、教程和灵感，返回笔记编号、作者、封面与点赞摘要。"
    "只浏览搜索结果，不拉取详情、不收藏、不写入数据。",
    object_schema(
        {
            "keyword": string_param(
                "小红书搜索关键词，不得包含用户的日记、待办等私人内容",
                minLength=1,
                maxLength=100,
            ),
        },
        required=["keyword"],
    ),
)
async def search_xhs(ctx: ToolContext, args: dict[str, Any]) -> list[dict[str, Any]]:
    keyword = _public_query(args.get("keyword"), "keyword", max_length=100)
    service = XhsService(ctx.settings)
    try:
        payload = await service.search(keyword, page=1)
    except AppError as exc:
        raise ToolError("小红书搜索暂时不可用，这次没查到，请稍后再试") from exc
    finally:
        await service.close()

    items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return []
    fields = ("note_id", "title", "author_nickname", "cover_url", "like_count")
    return [
        {field: item.get(field) for field in fields}
        for item in items[:8]
        if isinstance(item, dict)
    ]
