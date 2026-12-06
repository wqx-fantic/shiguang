from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings

# 敏感记录类型：只允许以聚合口径出现在模型上下文里，原文一律不外传。
# 改这个集合前先想清楚 docs/AI知识库问答方案.md 里的隐私约定。
SENSITIVE_JOURNAL_KINDS = frozenset({"period", "intimacy"})

# 单个工具返回给模型的条目上限，避免把上下文顶爆
MAX_TOOL_RESULT_ITEMS = 20


@dataclass(slots=True)
class ToolContext:
    user_id: uuid.UUID
    session: AsyncSession
    redis: Redis
    settings: Settings
    timezone: str
    # 仅保存用户这一轮直接输入的文字。公开搜索的 ori_question 必须用它，
    # 不能用拼接过附件摘要、文件正文或历史记录的模型提示。
    user_message: str = ""

    @property
    def tzinfo(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def today(self) -> date:
        return datetime.now(self.tzinfo).date()

    def parse_day(self, value: str | None, *, default: date | None = None) -> date:
        if not value:
            return default or self.today
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ToolError(f"日期格式应为 YYYY-MM-DD，收到 {value!r}") from exc


class ToolError(Exception):
    """工具执行中的可预期错误，会作为文本回给模型让它自己纠正。"""


ToolHandler = Callable[[ToolContext, dict[str, Any]], Awaitable[Any]]


@dataclass(slots=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: ToolHandler
    # 写操作先返回预览、由前端确认后再执行，模型无法单方面改数据
    requires_confirmation: bool = False

    def to_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass(slots=True)
class ToolRegistry:
    _tools: dict[str, ToolSpec] = field(default_factory=dict)

    def register(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        *,
        requires_confirmation: bool = False,
    ) -> Callable[[ToolHandler], ToolHandler]:
        def decorator(handler: ToolHandler) -> ToolHandler:
            if name in self._tools:
                raise RuntimeError(f"工具重复注册：{name}")
            self._tools[name] = ToolSpec(
                name=name,
                description=description,
                parameters=parameters,
                handler=handler,
                requires_confirmation=requires_confirmation,
            )
            return handler

        return decorator

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def specs(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def schemas(self) -> list[dict[str, Any]]:
        return [spec.to_schema() for spec in self._tools.values()]


registry = ToolRegistry()


def object_schema(
    properties: dict[str, Any], *, required: list[str] | None = None
) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required or [],
    }


def string_param(description: str, **extra: Any) -> dict[str, Any]:
    return {"type": "string", "description": description, **extra}


def integer_param(description: str, **extra: Any) -> dict[str, Any]:
    return {"type": "integer", "description": description, **extra}


def date_param(description: str) -> dict[str, Any]:
    return string_param(f"{description}，格式 YYYY-MM-DD")
