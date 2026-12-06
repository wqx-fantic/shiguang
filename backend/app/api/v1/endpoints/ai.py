from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.ai import (
    AiActionResult,
    AiChatRequest,
    AiConversationCleared,
    AiConversationDetail,
    AiConversationSummary,
    AiImageUploadUrlRequest,
    AiImageUploadUrlResponse,
    AiStatus,
)
from app.services.ai import AiService

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status", response_model=AiStatus)
async def status(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> AiStatus:
    return AiService(session, redis, settings).status()


@router.post("/chat")
async def chat(
    body: AiChatRequest,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> StreamingResponse:
    stream = AiService(session, redis, settings).stream_chat(user.id, body)
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            # Nginx 默认会缓冲上游响应，不关掉的话前端要等整段生成完才收到第一个字
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.post("/actions/{token}/confirm", response_model=AiActionResult)
async def confirm_action(
    token: str,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> AiActionResult:
    return await AiService(session, redis, settings).confirm_action(user.id, token)


@router.post("/actions/{token}/cancel", response_model=AiActionResult)
async def cancel_action(
    token: str,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> AiActionResult:
    return await AiService(session, redis, settings).cancel_action(user.id, token)


@router.delete("/conversations/{conversation_id}", response_model=AiConversationCleared)
async def clear_conversation(
    conversation_id: str,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> AiConversationCleared:
    await AiService(session, redis, settings).clear_conversation(user.id, conversation_id)
    return AiConversationCleared(conversation_id=conversation_id)


@router.get("/conversations", response_model=list[AiConversationSummary])
async def list_conversations(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> list[dict[str, Any]]:
    """历史会话列表（按最近更新倒序）。"""
    return await AiService(session, redis, settings).list_conversations(user.id)


@router.get("/conversations/{conversation_id}", response_model=AiConversationDetail)
async def get_conversation(
    conversation_id: str,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> AiConversationDetail:
    """读取单个会话的全部消息，前端据此恢复气泡。"""
    messages = await AiService(session, redis, settings).get_conversation(
        user.id, conversation_id
    )
    return AiConversationDetail(conversation_id=conversation_id, messages=messages)


@router.post("/images/upload-url", response_model=AiImageUploadUrlResponse)
async def image_upload_url(
    body: AiImageUploadUrlRequest,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> AiImageUploadUrlResponse:
    return await AiService(session, redis, settings).image_upload_url(user.id, body)
