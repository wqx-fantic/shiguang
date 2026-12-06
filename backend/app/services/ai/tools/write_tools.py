from __future__ import annotations

import uuid
from typing import Any

from pydantic import ValidationError

from app.schemas.todo import TodoCreate
from app.schemas.water import WaterEntryCreate
from app.services.ai.actions import PendingAction
from app.services.ai.tools.base import (
    ToolContext,
    ToolError,
    date_param,
    integer_param,
    object_schema,
    registry,
    string_param,
)


def _propose(tool: str, title: str, summary: str, arguments: dict[str, Any]) -> PendingAction:
    return PendingAction(
        token=uuid.uuid4().hex,
        tool=tool,
        title=title,
        summary=summary,
        arguments=arguments,
    )


def _validate(model: type, args: dict[str, Any]) -> dict[str, Any]:
    """提前跑一遍 Pydantic 校验。

    宁可现在报错让模型改参数，也不要把非法参数塞进待确认队列——
    否则用户点了确认才失败，体验上像是「确认按钮坏了」。
    """
    try:
        return model(**args).model_dump(mode="json", exclude_none=True)
    except ValidationError as exc:
        first = exc.errors()[0]
        field = ".".join(str(p) for p in first["loc"]) or "参数"
        raise ToolError(f"参数 {field} 不合法：{first['msg']}") from exc


@registry.register(
    "create_todo",
    "为用户新建一条待办。调用后会向用户弹出确认卡片，用户点确认才真正写入，"
    "所以你只需告诉用户「已经帮你准备好了，确认一下」，不要声称已经创建完成。",
    object_schema(
        {
            "title": string_param("待办标题，简明扼要"),
            "due_date": date_param("截止日期，默认今天"),
            "note": string_param("备注，可留空"),
            "priority": string_param("优先级", enum=["high", "normal"]),
            "tag": string_param("标签，可留空"),
        },
        required=["title"],
    ),
    requires_confirmation=True,
)
async def create_todo(ctx: ToolContext, args: dict[str, Any]) -> PendingAction:
    payload = {
        "title": (args.get("title") or "").strip(),
        "due_date": ctx.parse_day(args.get("due_date")).isoformat(),
        "note": args.get("note") or "",
        "priority": args.get("priority") or "normal",
        "tag": args.get("tag") or "",
    }
    clean = _validate(TodoCreate, payload)
    return _propose(
        "create_todo",
        "新建待办",
        f"{clean['title']}（截止 {clean['due_date']}）",
        clean,
    )


@registry.register(
    "log_water",
    "记录一次饮水。调用后会向用户弹出确认卡片，用户确认后才写入。",
    object_schema(
        {
            "amount_ml": integer_param("饮水量（毫升）", minimum=1, maximum=5000),
            "note": string_param("备注，可留空"),
        },
        required=["amount_ml"],
    ),
    requires_confirmation=True,
)
async def log_water(ctx: ToolContext, args: dict[str, Any]) -> PendingAction:
    payload = {"amount_ml": args.get("amount_ml"), "note": args.get("note") or ""}
    clean = _validate(WaterEntryCreate, payload)
    return _propose("log_water", "记录饮水", f"{clean['amount_ml']} 毫升", clean)
