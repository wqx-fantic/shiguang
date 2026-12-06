from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from app.core.errors import AppError
from app.services.ai.actions import PendingAction, PendingActionStore
from app.services.ai.client import CompletionDone, TextDelta, ToolCall, ZhipuClient
from app.services.ai.prompts import build_system_prompt
from app.services.ai.tools import ToolContext, ToolError, registry

logger = logging.getLogger(__name__)

# 工具返回给模型的 JSON 上限。超了模型也读不完，还挤掉后续轮次的预算。
MAX_TOOL_PAYLOAD_CHARS = 4000


@dataclass(slots=True)
class DeltaEvent:
    text: str


@dataclass(slots=True)
class ToolStartEvent:
    name: str


@dataclass(slots=True)
class ToolEndEvent:
    name: str


@dataclass(slots=True)
class StatusEvent:
    """给界面的阶段说明，不是模型的思维链。"""

    label: str


@dataclass(slots=True)
class ActionEvent:
    action: PendingAction


@dataclass(slots=True)
class FileEvent:
    attachment: dict[str, str]


@dataclass(slots=True)
class DoneEvent:
    content: str


AgentEvent = (
    DeltaEvent | ToolStartEvent | ToolEndEvent | StatusEvent | ActionEvent | FileEvent | DoneEvent
)


def _truncate(payload: Any) -> str:
    text = json.dumps(payload, ensure_ascii=False, default=str)
    if len(text) <= MAX_TOOL_PAYLOAD_CHARS:
        return text
    return text[:MAX_TOOL_PAYLOAD_CHARS] + "…（结果过长已截断，可缩小查询范围后重试）"


class Agent:
    """一轮用户输入 -> 若干次工具调用 -> 最终回答。

    对话、检索、简单任务共用这一个循环：区别只在模型选了哪个工具，
    不需要先做意图分类再分流。
    """

    def __init__(
        self,
        client: ZhipuClient,
        tool_ctx: ToolContext,
        actions: PendingActionStore,
    ) -> None:
        self._client = client
        self._ctx = tool_ctx
        self._actions = actions

    async def run(
        self,
        history: list[dict[str, Any]],
        user_content: str | list[dict[str, Any]],
        *,
        with_tools: bool = True,
        model: str | None = None,
    ) -> AsyncIterator[AgentEvent]:
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": build_system_prompt(self._ctx.today, self._ctx.timezone),
            },
            *history,
            {"role": "user", "content": user_content},
        ]
        tools = registry.schemas() if with_tools else None
        max_rounds = self._client.settings.max_tool_rounds
        final_text = ""

        for round_index in range(max_rounds):
            # 最后一轮不再给工具，逼模型用已有信息作答，避免无限调用
            round_tools = tools if round_index < max_rounds - 1 else None

            completion = None
            round_text: list[str] = []
            async for event in self._client.stream(messages, tools=round_tools, model=model):
                if isinstance(event, TextDelta):
                    round_text.append(event.text)
                    yield DeltaEvent(event.text)
                elif isinstance(event, CompletionDone):
                    completion = event.completion

            if completion is None:
                raise AppError("AI_EMPTY_RESPONSE", "AI 没有返回内容，请重试", status=502)

            final_text = "".join(round_text)
            if not completion.tool_calls:
                break

            messages.append(completion.to_message())
            for call in completion.tool_calls:
                yield ToolStartEvent(call.name)
                result, action = await self._invoke(call)
                if action is not None:
                    yield ActionEvent(action)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": _truncate(result),
                    }
                )
        else:
            logger.warning("Agent 达到最大工具轮次 %s，直接返回当前结果", max_rounds)

        yield DoneEvent(final_text)

    async def _invoke(self, call: ToolCall) -> tuple[Any, PendingAction | None]:
        spec = registry.get(call.name)
        if spec is None:
            return {"error": f"没有名为 {call.name} 的工具"}, None

        try:
            result = await spec.handler(self._ctx, call.parsed_arguments())
        except ToolError as exc:
            # 可预期的参数问题回给模型，让它自己改一次再试
            return {"error": str(exc)}, None
        except Exception:
            logger.exception("工具 %s 执行失败", call.name)
            return {"error": "工具执行失败，请换个方式回答用户"}, None

        if spec.requires_confirmation and isinstance(result, PendingAction):
            await self._actions.put(self._ctx.user_id, result)
            return (
                {
                    "status": "pending_confirmation",
                    "message": f"已向用户展示「{result.title}：{result.summary}」的确认卡片，"
                    "等待用户点击确认。请告诉用户确认后才会生效。",
                },
                result,
            )
        return result, None
