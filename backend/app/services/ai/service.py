from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from dataclasses import asdict
from pathlib import Path
from typing import Any

import boto3
import httpx
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.models.ai_chat import AiFile
from app.repositories import PreferenceRepository
from app.schemas.ai import (
    AiActionResult,
    AiChatRequest,
    AiImageUploadUrlRequest,
    AiImageUploadUrlResponse,
    AiStatus,
)
from app.services.ai import actions as action_ops
from app.services.ai.actions import PendingActionStore
from app.services.ai.agent import (
    ActionEvent,
    DeltaEvent,
    DoneEvent,
    FileEvent,
    StatusEvent,
    ToolEndEvent,
    ToolStartEvent,
)
from app.services.ai.client import ZhipuClient
from app.services.ai.pdf_text import read_pdf
from app.services.ai.runtime import PydanticRuntime
from app.services.ai.session import ConversationStore
from app.services.ai.tools import ToolContext, registry
from app.services.ai.transcript import TranscriptStore

# 与钩织图片一致：文件后缀从 content_type 兜底
_CONTENT_TYPE_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "text/plain": ".txt",
    "text/markdown": ".md",
    "text/csv": ".csv",
    "application/pdf": ".pdf",
}
_EXT_CONTENT_TYPE = {ext: content_type for content_type, ext in _CONTENT_TYPE_EXT.items()}
_ALLOWED_CONTENT_TYPES = frozenset(_CONTENT_TYPE_EXT)
_TEXT_TYPES = frozenset({"text/plain", "text/markdown", "text/csv"})
_MAX_EXTRACT_CHARS = 8000


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


class AiService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    def _require_enabled(self) -> None:
        if not self.settings.ai.enabled:
            raise AppError("AI_DISABLED", "AI 助手未配置，请先设置 AI_API_KEY", status=503)

    def status(self) -> AiStatus:
        return AiStatus(
            enabled=self.settings.ai.enabled,
            model=self.settings.ai.chat_model,
            tools=[spec.name for spec in registry.specs()],
        )

    async def _timezone(self, user_id: uuid.UUID) -> str:
        pref = await PreferenceRepository(self.session).ensure(user_id)
        return pref.timezone

    async def list_conversations(self, user_id: uuid.UUID) -> list[dict[str, Any]]:
        return await TranscriptStore(self.session).list_summaries(user_id)

    async def get_conversation(self, user_id: uuid.UUID, conversation_id: str) -> list[dict]:
        parsed = _parse_uuid(conversation_id)
        if parsed is None:
            return []
        return await TranscriptStore(self.session).public_messages(user_id, parsed)

    async def stream_chat(
        self, user_id: uuid.UUID, body: AiChatRequest
    ) -> AsyncIterator[str]:
        """把 Agent 事件翻译成 SSE 帧。

        异常在这里就地转成 error 帧：响应头早已发出，此时再抛出去
        前端只会看到连接莫名断掉，拿不到任何原因。
        """
        self._require_enabled()

        transcript = TranscriptStore(self.session)
        conversation = await transcript.open(user_id, _parse_uuid(body.conversation_id))
        conversation_id = str(conversation.id)
        yield _sse("start", {"conversation_id": conversation_id})
        yield _sse("status", {"label": "正在读取对话"})

        try:
            timezone = await self._timezone(user_id)
            history = await transcript.model_history(
                user_id,
                conversation.id,
                limit=self.settings.ai.history_turns * 2,
            )
            files = await transcript.files_for_user(user_id, body.file_ids)
            if files or body.images:
                yield _sse("status", {"label": "正在看附件"})
            caption, file_note, attachments, images = await self._prepare_files(files, body)
            yield _sse("status", {"label": "正在思考"})

            ctx = ToolContext(
                user_id=user_id,
                session=self.session,
                redis=self.redis,
                settings=self.settings,
                timezone=timezone,
                user_message=body.message,
            )
            runtime = PydanticRuntime(self.settings.ai, ctx)
            user_content = _join_parts(body.message, caption, file_note) or (
                "请看这些图片。" if images else "用户发来了附件。"
            )

            answer = ""
            exported: list[dict[str, str]] = []
            async for event in runtime.run(
                history, user_content, summary=conversation.summary, images=images
            ):
                if isinstance(event, DeltaEvent):
                    yield _sse("delta", {"text": event.text})
                elif isinstance(event, ToolStartEvent):
                    yield _sse("tool", {"name": event.name})
                elif isinstance(event, ToolEndEvent):
                    yield _sse("tool_end", {"name": event.name})
                elif isinstance(event, StatusEvent):
                    yield _sse("status", {"label": event.label})
                elif isinstance(event, ActionEvent):
                    yield _sse("action", asdict(event.action))
                elif isinstance(event, FileEvent):
                    exported.append(event.attachment)
                    yield _sse("file", event.attachment)
                elif isinstance(event, DoneEvent):
                    answer = event.content

            await transcript.append_turn(
                conversation,
                user_text=body.message,
                assistant_text=answer,
                user_blocks={
                    "attachments": attachments,
                    "caption": caption,
                    "file_note": file_note,
                },
                assistant_blocks={"attachments": exported},
                model=self.settings.ai.chat_model,
            )
            for item in exported:
                file_id = _parse_uuid(item.get("file_id"))
                if file_id is None:
                    continue
                record = await self.session.get(AiFile, file_id)
                if record is not None and record.user_id == user_id:
                    record.conversation_id = conversation.id
            for item in files:
                item.conversation_id = conversation.id
                item.status = "ready"
            await transcript.refresh_summary(
                conversation, keep=self.settings.ai.history_turns * 2
            )
            await self.session.commit()
            yield _sse("done", {"conversation_id": conversation_id})
        except AppError as exc:
            await self.session.rollback()
            yield _sse("error", {"code": exc.code, "message": exc.message})
        except Exception:  # noqa: BLE001 - 兜底，保证前端总能收到终止帧
            await self.session.rollback()
            yield _sse("error", {"code": "AI_INTERNAL_ERROR", "message": "AI 服务异常，请稍后再试"})

    async def confirm_action(self, user_id: uuid.UUID, token: str) -> AiActionResult:
        self._require_enabled()
        store = PendingActionStore(self.redis)
        action = await store.take(user_id, token)
        detail = await action_ops.execute(
            action,
            user_id=user_id,
            session=self.session,
            redis=self.redis,
            settings=self.settings,
        )
        return AiActionResult(executed=True, detail=detail)

    async def cancel_action(self, user_id: uuid.UUID, token: str) -> AiActionResult:
        await PendingActionStore(self.redis).discard(user_id, token)
        return AiActionResult(executed=False)

    async def clear_conversation(self, user_id: uuid.UUID, conversation_id: str) -> None:
        parsed = _parse_uuid(conversation_id)
        if parsed is None:
            return
        await TranscriptStore(self.session).clear(user_id, parsed)
        # 旧 Redis 会话一并清掉，避免切换期间列表里还出现过期条目
        await ConversationStore(self.redis, self.settings.ai).clear(user_id, conversation_id)

    async def image_upload_url(
        self,
        user_id: uuid.UUID,
        body: AiImageUploadUrlRequest,
    ) -> AiImageUploadUrlResponse:
        """为 AI 对话图片签发 MinIO 预签名直传 URL（与钩织图片同一套机制）。"""
        storage = self.settings.storage
        if not storage.enabled:
            raise AppError("STORAGE_NOT_CONFIGURED", "对象存储未配置", status=503)
        ext = Path(body.filename).suffix.lower() if body.filename else ""
        content_type = body.content_type
        if content_type not in _ALLOWED_CONTENT_TYPES:
            content_type = _EXT_CONTENT_TYPE.get(ext, content_type)
        if content_type not in _ALLOWED_CONTENT_TYPES:
            raise AppError("UNSUPPORTED_FILE_TYPE", "暂不支持这种文件格式", status=400)
        if not ext:
            ext = _CONTENT_TYPE_EXT.get(content_type, ".bin")
        object_key = f"ai/{user_id}/{uuid.uuid4()}{ext}"

        client = boto3.client(
            "s3",
            endpoint_url=storage.endpoint_url,
            aws_access_key_id=storage.access_key,
            aws_secret_access_key=storage.secret_key,
            region_name=storage.region or "us-east-1",
        )
        upload_url = client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": storage.bucket,
                "Key": object_key,
                "ContentType": content_type,
                "CacheControl": "public, max-age=31536000, immutable",
            },
            ExpiresIn=3600,
        )
        public_url = self._storage_public_url(object_key)
        record = AiFile(
            user_id=user_id,
            object_key=object_key,
            filename=body.filename or object_key.rsplit("/", 1)[-1],
            content_type=content_type,
            kind=_file_kind(content_type),
            status="pending",
        )
        self.session.add(record)
        await self.session.flush()
        return AiImageUploadUrlResponse(
            file_id=record.id,
            upload_url=upload_url,
            object_key=object_key,
            public_url=public_url,
            content_type=content_type,
        )

    async def _prepare_files(
        self, files: list[AiFile], body: AiChatRequest
    ) -> tuple[str, str, list[dict[str, str]], list[tuple[str, bytes]]]:
        """文本文件读出正文。图片尽量直接随本轮发给模型，避免先单独看图再对话。"""
        image_urls = [
            (self._storage_public_url(item.object_key), item.content_type)
            for item in files
            if item.kind == "image"
        ]
        seen = {url for url, _ in image_urls}
        image_urls.extend(
            (url, "image/jpeg") for url in body.images if url not in seen
        )
        images = await _load_images(image_urls)
        caption = ""
        if image_urls and not images:
            caption = await self._describe_images([url for url, _ in image_urls], body.message)

        notes: list[str] = []
        attachments: list[dict[str, str]] = []
        for item in files:
            url = self._storage_public_url(item.object_key)
            attachments.append(
                {
                    "file_id": str(item.id),
                    "url": url,
                    "filename": item.filename,
                    "content_type": item.content_type,
                    "kind": item.kind,
                }
            )
            if item.kind == "image":
                if caption:
                    item.extracted_text = caption[:_MAX_EXTRACT_CHARS]
                continue
            if item.content_type in _TEXT_TYPES:
                extracted = await _fetch_text(url)
                item.extracted_text = extracted
                if extracted:
                    notes.append(f"文件 {item.filename or '附件'} 的正文：\n{extracted}")
                    continue
            if item.content_type == "application/pdf":
                payload = await _fetch_bytes(url, limit=_MAX_PDF_BYTES)
                extracted, pages = (
                    await asyncio.to_thread(read_pdf, payload, max_chars=_MAX_EXTRACT_CHARS)
                    if payload
                    else ("", [])
                )
                item.extracted_text = extracted
                if extracted:
                    notes.append(f"文件 {item.filename or '附件'} 的正文：\n{extracted}")
                for page in pages:
                    if len(images) >= 4:
                        break
                    images.append(("image/png", page))
                if not extracted and not pages:
                    name = item.filename or item.object_key
                    notes.append(f"用户附带了文件 {name}，已保存，但没有读出正文。")
                elif not extracted:
                    notes.append(
                        f"文件 {item.filename or '附件'} 没有文字层，已改成页面图片，请直接看图。"
                    )
                continue
            notes.append(
                f"用户附带了文件 {item.filename or item.object_key}，已保存，当前不能解析正文。"
            )
        return caption, "\n\n".join(notes), attachments, images

    async def _describe_images(self, urls: list[str], question: str) -> str:
        client = ZhipuClient(self.settings.ai)
        try:
            completion = await client.complete(
                [
                    {
                        "role": "user",
                        "content": [
                            *({"type": "image_url", "image_url": {"url": url}} for url in urls[:4]),
                            {
                                "type": "text",
                                "text": (
                                    "请用中文客观描述这些图片里能看到的内容，不要发挥。"
                                    f"用户接着想问：{question}"
                                ),
                            },
                        ],
                    }
                ],
                model=self.settings.ai.vision_model,
            )
        except AppError:
            return ""
        return completion.content.strip()

    def _storage_public_url(self, object_key: str) -> str:
        storage = self.settings.storage
        if storage.public_base_url:
            return f"{storage.public_base_url.rstrip('/')}/{object_key}"
        if storage.endpoint_url and storage.bucket:
            return f"{storage.endpoint_url.rstrip('/')}/{storage.bucket}/{object_key}"
        return object_key


def _parse_uuid(value: str | None) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


def _file_kind(content_type: str) -> str:
    if content_type.startswith("image/"):
        return "image"
    if content_type in _TEXT_TYPES or content_type == "application/pdf":
        return "document"
    return "other"


_MAX_IMAGE_BYTES = 4_000_000
_MAX_PDF_BYTES = 20_000_000


async def _load_images(items: list[tuple[str, str]]) -> list[tuple[str, bytes]]:
    loaded: list[tuple[str, bytes]] = []
    for url, content_type in items[:4]:
        data = await _fetch_bytes(url)
        if data:
            loaded.append((content_type or "image/jpeg", data))
    return loaded


async def _fetch_bytes(url: str, *, limit: int = _MAX_IMAGE_BYTES) -> bytes:
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(url)
            response.raise_for_status()
    except httpx.HTTPError:
        return b""
    if len(response.content) > limit:
        return b""
    return response.content


def _join_parts(*parts: str) -> str:
    return "\n\n".join(part.strip() for part in parts if part and part.strip())


async def _fetch_text(url: str) -> str:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(url)
            response.raise_for_status()
    except httpx.HTTPError:
        return ""
    text = response.text[:_MAX_EXTRACT_CHARS]
    return text.strip()
