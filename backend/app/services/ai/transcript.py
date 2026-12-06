from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_chat import AiConversation, AiFile, AiMessage

_TITLE_MAX = 30
_SNIPPET_MAX = 72


def _clip(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "…"


class TranscriptStore:
    """会话原文的数据库存储。Redis 不再保存聊天正文。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def open(self, user_id: uuid.UUID, conversation_id: uuid.UUID | None) -> AiConversation:
        if conversation_id is not None:
            found = await self._session.get(AiConversation, conversation_id)
            if found is not None and found.user_id == user_id and found.deleted_at is None:
                return found
        conversation = AiConversation(user_id=user_id, title="新对话")
        self._session.add(conversation)
        await self._session.flush()
        return conversation

    async def model_history(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID, *, limit: int
    ) -> list[dict[str, str]]:
        rows = await self._messages(user_id, conversation_id)
        kept = rows[-limit:]
        history: list[dict[str, str]] = []
        for row in kept:
            text = _model_text(row)
            if text:
                history.append({"role": row.role, "content": text})
        return history

    async def public_messages(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> list[dict]:
        rows = await self._messages(user_id, conversation_id)
        return [
            {
                "role": row.role,
                "content": row.content,
                "attachments": list((row.blocks or {}).get("attachments") or []),
            }
            for row in rows
        ]

    async def append_turn(
        self,
        conversation: AiConversation,
        *,
        user_text: str,
        assistant_text: str,
        user_blocks: dict,
        model: str | None,
        assistant_blocks: dict | None = None,
    ) -> None:
        now = datetime.now(UTC)
        if user_text.strip() or user_blocks.get("attachments"):
            self._session.add(
                AiMessage(
                    conversation_id=conversation.id,
                    user_id=conversation.user_id,
                    role="user",
                    content=user_text,
                    blocks=user_blocks,
                )
            )
            if conversation.title in ("", "新对话"):
                if user_text.strip():
                    conversation.title = _clip(user_text, _TITLE_MAX)
                else:
                    names = [
                        item.get("filename")
                        for item in user_blocks.get("attachments") or []
                        if isinstance(item, dict) and item.get("filename")
                    ]
                    if names:
                        conversation.title = _clip(str(names[0]), _TITLE_MAX)
        assistant_blocks = assistant_blocks or {}
        if assistant_text.strip() or assistant_blocks.get("attachments"):
            self._session.add(
                AiMessage(
                    conversation_id=conversation.id,
                    user_id=conversation.user_id,
                    role="assistant",
                    content=assistant_text,
                    blocks=assistant_blocks,
                    model=model,
                )
            )
        conversation.updated_at = now
        await self._session.flush()

    async def refresh_summary(self, conversation: AiConversation, *, keep: int) -> None:
        """窗口之外的用户原话收成一段摘要，下一轮放进指令，不再整段送进模型。"""
        rows = await self._messages(conversation.user_id, conversation.id)
        older = rows[:-keep] if len(rows) > keep else []
        texts = [row.content.strip() for row in older if row.role == "user" and row.content.strip()]
        conversation.summary = _clip("；".join(texts), 400) if texts else conversation.summary

    async def list_summaries(self, user_id: uuid.UUID) -> list[dict]:
        result = await self._session.execute(
            select(AiConversation)
            .where(AiConversation.user_id == user_id, AiConversation.deleted_at.is_(None))
            .order_by(AiConversation.updated_at.desc())
        )
        items = []
        for conversation in result.scalars():
            messages = await self._messages(user_id, conversation.id)
            user_turns = sum(1 for m in messages if m.role == "user")
            snippet = ""
            for row in reversed(messages):
                if row.content.strip():
                    snippet = _clip(row.content, _SNIPPET_MAX)
                    break
            items.append(
                {
                    "id": str(conversation.id),
                    "title": conversation.title,
                    "snippet": snippet,
                    "updated_at": conversation.updated_at.isoformat(),
                    "turns": user_turns,
                }
            )
        return items

    async def clear(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> None:
        conversation = await self._session.get(AiConversation, conversation_id)
        if conversation is None or conversation.user_id != user_id or conversation.deleted_at:
            return
        conversation.deleted_at = datetime.now(UTC)

    async def files_for_user(self, user_id: uuid.UUID, file_ids: list[uuid.UUID]) -> list[AiFile]:
        if not file_ids:
            return []
        result = await self._session.execute(
            select(AiFile).where(AiFile.user_id == user_id, AiFile.id.in_(file_ids))
        )
        found = {row.id: row for row in result.scalars()}
        return [found[file_id] for file_id in file_ids if file_id in found]

    async def _messages(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> list[AiMessage]:
        result = await self._session.execute(
            select(AiMessage)
            .where(
                AiMessage.user_id == user_id,
                AiMessage.conversation_id == conversation_id,
            )
            .order_by(AiMessage.created_at.asc())
        )
        return list(result.scalars())


def _model_text(row: AiMessage) -> str:
    parts = [row.content.strip()]
    blocks = row.blocks or {}
    caption = (blocks.get("caption") or "").strip()
    if caption:
        parts.append(f"[图片内容]\n{caption}")
    note = (blocks.get("file_note") or "").strip()
    if note:
        parts.append(note)
    return "\n\n".join(part for part in parts if part)
