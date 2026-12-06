from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field, model_validator


class AiChatRequest(BaseModel):
    message: str = Field(default="", max_length=4000)
    conversation_id: str | None = Field(default=None, max_length=64)
    # 已入库的附件。图片会先做视觉描述，再进入带工具的对话。
    file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=4)
    # 旧客户端只传公开地址；新客户端传 file_ids。
    images: list[str] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def require_payload(self) -> AiChatRequest:
        if not self.message.strip() and not self.file_ids and not self.images:
            raise ValueError("请输入内容或附上文件")
        return self


class AiStatus(BaseModel):
    enabled: bool
    model: str
    tools: list[str]


class AiActionPreview(BaseModel):
    token: str
    tool: str
    title: str
    summary: str
    arguments: dict[str, Any]


class AiActionResult(BaseModel):
    executed: bool
    detail: dict[str, Any] = Field(default_factory=dict)


class AiConversationCleared(BaseModel):
    conversation_id: str


class AiConversationSummary(BaseModel):
    """历史会话列表条目。"""

    id: str
    title: str
    updated_at: str
    turns: int
    snippet: str = ""


class AiConversationDetail(BaseModel):
    """单个会话的全部消息，用于前端恢复气泡。"""

    conversation_id: str
    messages: list[dict[str, Any]]


class AiImageUploadUrlRequest(BaseModel):
    filename: str = Field(default="", max_length=255)
    content_type: str = Field(default="image/jpeg", max_length=64)


class AiImageUploadUrlResponse(BaseModel):
    file_id: uuid.UUID
    upload_url: str
    object_key: str
    public_url: str
    # 预签名里锁定的类型。浏览器直传必须带同一个 Content-Type，否则对象存储会拒绝。
    content_type: str
