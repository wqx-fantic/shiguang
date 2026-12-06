from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from redis.asyncio import Redis

from app.core.config import AISettings

# 只保留对话轮次，工具调用的中间消息不落盘：
# 下一轮重放旧的 tool_calls 没有意义，还会把上下文撑爆。
_ROLES_TO_PERSIST = {"user", "assistant"}

def session_key(user_id: uuid.UUID, conversation_id: str) -> str:
    return f"ai:conv:{user_id}:{conversation_id}"


def meta_key(user_id: uuid.UUID, conversation_id: str) -> str:
    return f"ai:conv:meta:{user_id}:{conversation_id}"


# 会话列表标题 / 摘要的截断长度
_TITLE_MAX_CHARS = 30
_SNIPPET_MAX_CHARS = 72


def new_conversation_id() -> str:
    return uuid.uuid4().hex


def _clip(text: str, max_chars: int) -> str:
    text = text.strip()
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "…"


def _title_from(messages: list[dict[str, Any]]) -> str:
    for m in messages:
        if m.get("role") == "user" and (m.get("content") or "").strip():
            return _clip(m["content"], _TITLE_MAX_CHARS)
    return "新对话"


def _snippet_from(messages: list[dict[str, Any]]) -> str:
    """优先取末条 assistant，否则末条 user，供列表卡片副文案。"""
    for m in reversed(messages):
        role = m.get("role")
        content = (m.get("content") or "").strip()
        if role in ("assistant", "user") and content:
            return _clip(content, _SNIPPET_MAX_CHARS)
    return ""


class ConversationStore:
    """会话消息 + 会话列表元数据，都存 Redis。

    消息与元数据分开两个 key，但使用同一个 TTL：
    会话过期时列表条目也随之消失，不会出现「列表里有、点开是空的」。
    """

    def __init__(self, redis: Redis, settings: AISettings) -> None:
        self._redis = redis
        self._settings = settings

    async def history(self, user_id: uuid.UUID, conversation_id: str) -> list[dict[str, Any]]:
        raw = await self._redis.get(session_key(user_id, conversation_id))
        if not raw:
            return []
        try:
            messages = json.loads(raw)
        except json.JSONDecodeError:
            return []
        return messages if isinstance(messages, list) else []

    async def append(
        self,
        user_id: uuid.UUID,
        conversation_id: str,
        messages: list[dict[str, Any]],
    ) -> None:
        kept = [
            {"role": m["role"], "content": m.get("content") or ""}
            for m in messages
            if m.get("role") in _ROLES_TO_PERSIST and (m.get("content") or "").strip()
        ]
        if not kept:
            return
        history = await self.history(user_id, conversation_id)
        history.extend(kept)
        # 一轮 = user + assistant，所以按 2 倍轮数裁剪
        history = history[-self._settings.history_turns * 2 :]
        ttl = self._settings.session_ttl_seconds
        await self._redis.set(
            session_key(user_id, conversation_id),
            json.dumps(history, ensure_ascii=False),
            ex=ttl,
        )
        await self._touch_meta(user_id, conversation_id, kept, ttl)

    async def _touch_meta(
        self,
        user_id: uuid.UUID,
        conversation_id: str,
        kept: list[dict[str, Any]],
        ttl: int,
    ) -> None:
        raw = await self._redis.get(meta_key(user_id, conversation_id))
        meta: dict[str, Any] = json.loads(raw) if raw else {}
        title = meta.get("title") or _title_from(kept)
        # 用完整历史算摘要，避免只看本轮 kept
        history_for_snippet = await self.history(user_id, conversation_id)
        snippet = _snippet_from(history_for_snippet or kept)
        await self._redis.set(
            meta_key(user_id, conversation_id),
            json.dumps(
                {
                    "title": title,
                    "snippet": snippet,
                    "updated_at": datetime.now(UTC).isoformat(),
                    # 累计轮数（用户消息数），不随 12 轮裁剪而缩水
                    "turns": int(meta.get("turns") or 0) + 1,
                },
                ensure_ascii=False,
            ),
            ex=ttl,
        )

    async def list(self, user_id: uuid.UUID) -> list[dict[str, Any]]:
        """按最近更新时间倒序列出全部会话摘要。

        以消息 key 为准、meta key 为补充：老会话（meta 未写入前创建的）
        也能出现在列表里，标题从消息推导，更新时间缺省排最后。
        """
        items: list[dict[str, Any]] = []
        async for key in self._redis.scan_iter(
            match=f"ai:conv:{user_id}:*", count=100
        ):
            conversation_id = key.rsplit(":", 1)[-1]
            raw = await self._redis.get(key)
            if not raw:
                continue
            try:
                messages = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(messages, list) or not messages:
                continue

            meta_raw = await self._redis.get(meta_key(user_id, conversation_id))
            meta: dict[str, Any] = json.loads(meta_raw) if meta_raw else {}
            title = meta.get("title") or _title_from(messages)
            snippet = meta.get("snippet") or _snippet_from(messages)
            turns = int(meta.get("turns") or 0)
            if not turns:
                turns = sum(1 for m in messages if m.get("role") == "user")
            items.append(
                {
                    "id": conversation_id,
                    "title": title,
                    "snippet": snippet,
                    "updated_at": meta.get("updated_at") or "",
                    "turns": turns,
                }
            )
        items.sort(key=lambda x: x["updated_at"], reverse=True)
        return items

    async def clear(self, user_id: uuid.UUID, conversation_id: str) -> None:
        await self._redis.delete(session_key(user_id, conversation_id))
        await self._redis.delete(meta_key(user_id, conversation_id))
