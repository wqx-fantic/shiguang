"""把模型写好的正文存成文件。不需要用户再点确认。"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass
from typing import Any

import boto3

from app.core.config import Settings
from app.models.ai_chat import AiFile
from app.services.ai.export_bytes import ExportError, build_bytes, safe_filename
from app.services.ai.tools.base import (
    ToolContext,
    ToolError,
    object_schema,
    registry,
    string_param,
)


@dataclass(slots=True)
class ExportedFile:
    file_id: str
    url: str
    filename: str
    content_type: str
    kind: str = "document"

    def attachment(self) -> dict[str, str]:
        return {
            "file_id": self.file_id,
            "url": self.url,
            "filename": self.filename,
            "content_type": self.content_type,
            "kind": self.kind,
        }


def _prepare(args: dict[str, Any]) -> tuple[bytes, str, str, str]:
    data, content_type, fmt = build_bytes(
        str(args.get("format") or ""),
        str(args.get("content") or ""),
        title=str(args.get("title") or ""),
    )
    filename = safe_filename(str(args.get("filename") or ""), fmt)
    return data, content_type, fmt, filename


@registry.register(
    "export_file",
    "把用户要下载或导出的内容存成文件。format 只能是 txt、md、csv、xlsx、pdf。"
    "调用成功后界面会显示下载链接，用一句话告诉用户可以下载，不要把整篇正文再贴进对话。",
    object_schema(
        {
            "filename": string_param("文件名，例如 本周待办.xlsx"),
            "format": string_param(
                "txt、md、csv、xlsx 或 pdf",
                enum=["txt", "md", "csv", "xlsx", "pdf"],
            ),
            "content": string_param("文件正文。csv 和 xlsx 用逗号分隔并带表头；不要写说明性废话。"),
            "title": string_param("可选标题。pdf 写在第一页，xlsx 用作工作表名"),
        },
        required=["filename", "format", "content"],
    ),
)
async def export_file(ctx: ToolContext, args: dict[str, Any]) -> ExportedFile:
    if not ctx.settings.storage.enabled:
        raise ToolError("对象存储未开启，暂时不能生成文件")
    try:
        data, content_type, fmt, filename = await asyncio.to_thread(_prepare, args)
    except ExportError as exc:
        raise ToolError(str(exc)) from exc

    object_key = f"ai/{ctx.user_id}/{uuid.uuid4().hex}{filename[filename.rfind('.'):]}"
    await asyncio.to_thread(_put_object, ctx.settings, object_key, data, content_type.split(";")[0])
    record = AiFile(
        user_id=ctx.user_id,
        object_key=object_key,
        filename=filename,
        content_type=content_type.split(";")[0],
        size=len(data),
        kind="document",
        extracted_text=str(args.get("content") or "")[:8000],
        status="ready",
    )
    ctx.session.add(record)
    await ctx.session.flush()
    return ExportedFile(
        file_id=str(record.id),
        url=_public_url(ctx.settings, object_key),
        filename=filename,
        content_type=content_type.split(";")[0],
    )


def _put_object(settings: Settings, object_key: str, data: bytes, content_type: str) -> None:
    storage = settings.storage
    client = boto3.client(
        "s3",
        endpoint_url=storage.endpoint_url,
        aws_access_key_id=storage.access_key,
        aws_secret_access_key=storage.secret_key,
        region_name=storage.region or "us-east-1",
    )
    client.put_object(
        Bucket=storage.bucket,
        Key=object_key,
        Body=data,
        ContentType=content_type,
    )


def _public_url(settings: Settings, object_key: str) -> str:
    storage = settings.storage
    if storage.public_base_url:
        return f"{storage.public_base_url.rstrip('/')}/{object_key}"
    if storage.endpoint_url and storage.bucket:
        return f"{storage.endpoint_url.rstrip('/')}/{storage.bucket}/{object_key}"
    return object_key
