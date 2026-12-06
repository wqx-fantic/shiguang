from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field, create_model
from pydantic_ai import Agent, RunContext
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    UserPromptPart,
)
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.profiles.openai import OpenAIModelProfile
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.settings import ModelSettings
from pydantic_ai.tools import Tool
from pydantic_ai.usage import UsageLimits

from app.core.config import AISettings
from app.services.ai.actions import PendingAction, PendingActionStore
from app.services.ai.agent import (
    ActionEvent,
    AgentEvent,
    DeltaEvent,
    DoneEvent,
    FileEvent,
    ToolEndEvent,
    ToolStartEvent,
)
from app.services.ai.prompts import build_system_prompt
from app.services.ai.skills import extra_instructions
from app.services.ai.tool_leak import TextGate, is_leaked_tool_call, leaked_tool_name, strip_leak
from app.services.ai.tool_router import select_tool_names
from app.services.ai.tools import ToolContext, ToolError, registry
from app.services.ai.tools.base import ToolSpec
from app.services.ai.tools.export_tools import ExportedFile

MAX_TOOL_PAYLOAD_CHARS = 4000

logger = logging.getLogger(__name__)


@dataclass
class TurnDeps:
    tool_ctx: ToolContext
    actions: list[PendingAction] = field(default_factory=list)
    files: list[dict[str, str]] = field(default_factory=list)


def chat_model(
    settings: AISettings,
    name: str | None = None,
    *,
    base_url: str | None = None,
    api_key: str | None = None,
) -> OpenAIChatModel:
    """任意 OpenAI 兼容接口。关掉提供方不支持的 strict 工具模式。"""
    return OpenAIChatModel(
        name or settings.chat_model,
        provider=OpenAIProvider(
            base_url=base_url or settings.base_url,
            api_key=api_key or settings.api_key.get_secret_value(),
        ),
        profile=OpenAIModelProfile(
            openai_supports_strict_tool_definition=False,
        ),
    )


def fallback_model(settings: AISettings) -> OpenAIChatModel | None:
    """主模型失败时的备用。优先用另一套服务商凭据，否则用同一接口上的备用模型名。"""
    key = settings.fallback_api_key.get_secret_value()
    if key and settings.fallback_base_url and settings.fallback_chat_model:
        return chat_model(
            settings,
            settings.fallback_chat_model,
            base_url=settings.fallback_base_url,
            api_key=key,
        )
    if settings.chat_model_fallback:
        return chat_model(settings, settings.chat_model_fallback)
    return None


def model_settings(settings: AISettings) -> ModelSettings:
    body: dict[str, Any] = {}
    if not settings.enable_thinking:
        body["thinking"] = {"type": "disabled"}
    return ModelSettings(
        max_tokens=settings.max_output_tokens,
        extra_body=body or None,
    )


def to_model_history(rows: list[dict[str, str]]) -> list[ModelMessage]:
    history: list[ModelMessage] = []
    for row in rows:
        content = row.get("content") or ""
        if not content:
            continue
        if row.get("role") == "assistant":
            history.append(ModelResponse(parts=[TextPart(content=content)]))
        else:
            history.append(ModelRequest(parts=[UserPromptPart(content=content)]))
    return history


_CACHED_TOOLS: list[Tool[TurnDeps]] | None = None


def build_tools(names: set[str] | None = None) -> list[Tool[TurnDeps]]:
    """工具模型只建一次。names 为 None 时返回全部，空集表示这一轮不挂工具。"""
    global _CACHED_TOOLS
    if _CACHED_TOOLS is None:
        _CACHED_TOOLS = [_tool_from_spec(spec) for spec in registry.specs()]
    if names is None:
        return _CACHED_TOOLS
    return [tool for tool in _CACHED_TOOLS if tool.name in names]


def _tool_from_spec(spec: ToolSpec) -> Tool[TurnDeps]:
    params = _params_model(spec.name, spec.parameters)

    async def run(ctx: RunContext[TurnDeps], arguments: BaseModel) -> str:
        payload = arguments.model_dump(exclude_none=True)
        try:
            result = await spec.handler(ctx.deps.tool_ctx, payload)
        except ToolError as exc:
            return json.dumps({"error": str(exc)}, ensure_ascii=False)
        except Exception:
            logger.exception("工具 %s 执行失败", spec.name)
            return json.dumps({"error": "工具执行失败，请换个方式回答用户"}, ensure_ascii=False)
        return await settle_tool_result(ctx.deps, result)

    run.__name__ = spec.name
    run.__annotations__["arguments"] = params
    return Tool(
        run,
        takes_ctx=True,
        name=spec.name,
        description=spec.description,
        strict=False,
    )


def _params_model(name: str, schema: dict[str, Any]) -> type[BaseModel]:
    properties = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    fields: dict[str, Any] = {}
    for key, prop in properties.items():
        annotation = _annotation(prop)
        description = prop.get("description") or ""
        if key in required:
            fields[key] = (annotation, Field(description=description))
        else:
            fields[key] = (annotation | None, Field(default=None, description=description))
    if not fields:
        fields["note"] = (str | None, Field(default=None, description="无参数可留空"))
    # 每个工具闭包都引用同名 arguments，模型名必须唯一
    return create_model(f"{name}_args", **fields)


def _annotation(prop: dict[str, Any]) -> Any:
    kind = prop.get("type")
    if kind == "integer":
        return int
    if kind == "number":
        return float
    if kind == "boolean":
        return bool
    if kind == "array":
        return list[str]
    return str


async def settle_tool_result(deps: TurnDeps, result: Any) -> str:
    if isinstance(result, PendingAction):
        await PendingActionStore(deps.tool_ctx.redis).put(deps.tool_ctx.user_id, result)
        deps.actions.append(result)
        return "已提交给用户确认，请告诉用户确认后才生效，不要声称已经完成。"
    if isinstance(result, ExportedFile):
        deps.files.append(result.attachment())
        return "文件已生成，下载链接已展示给用户。用一句话告诉用户可以下载，不要重复正文。"
    return _truncate(result)


def _truncate(payload: Any) -> str:
    if isinstance(payload, str):
        text = payload
    else:
        text = json.dumps(payload, ensure_ascii=False, default=str)
    if len(text) <= MAX_TOOL_PAYLOAD_CHARS:
        return text
    return text[:MAX_TOOL_PAYLOAD_CHARS] + "…（结果过长已截断，可缩小查询范围后重试）"


class PydanticRuntime:
    """Pydantic AI 跑一轮。会话原文仍由调用方写入数据库。"""

    def __init__(self, settings: AISettings, tool_ctx: ToolContext) -> None:
        self._settings = settings
        self._deps = TurnDeps(tool_ctx=tool_ctx)

    async def run(
        self,
        history: list[dict[str, str]],
        user_content: str,
        *,
        summary: str = "",
        images: list[tuple[str, bytes]] | None = None,
    ) -> AsyncIterator[AgentEvent]:
        instructions = build_system_prompt(self._deps.tool_ctx.today, self._deps.tool_ctx.timezone)
        if summary.strip():
            instructions += f"\n\n更早对话的摘要：\n{summary.strip()}"
        skill_text = extra_instructions(user_content)
        if skill_text:
            instructions += "\n\n" + skill_text

        toolsets = _mcp_toolsets(self._settings.mcp_urls)
        tools = build_tools(
            select_tool_names(
                user_content,
                web_search_available=bool(self._settings.api_key.get_secret_value()),
            )
        )
        prompt = _user_prompt(user_content, images or [])
        agent = self._agent(chat_model(self._settings), tools, toolsets, instructions)
        limits = UsageLimits(request_limit=self._settings.max_tool_rounds + 1)
        emitted = False
        try:
            guarded = self._guard(
                self._stream(agent, prompt, history, limits),
                user_content,
                history,
                instructions,
                limits,
            )
            async for event in guarded:
                emitted = True
                yield event
        except ModelHTTPError as exc:
            # 已经把增量或确认卡推给前端后再换模型，会重复执行工具、重复出字。
            backup = None if emitted or not _retryable(exc) else fallback_model(self._settings)
            if backup is None:
                raise
            logger.warning("主模型不可用，改用备用模型")
            fallback = self._agent(backup, tools, toolsets, instructions)
            async for event in self._guard(
                self._stream(fallback, prompt, history, limits),
                user_content,
                history,
                instructions,
                limits,
            ):
                yield event

    def _agent(
        self,
        model: OpenAIChatModel,
        tools: list[Tool[TurnDeps]],
        toolsets: list[Any],
        instructions: str,
    ) -> Agent[TurnDeps, str]:
        return Agent(
            model,
            deps_type=TurnDeps,
            tools=tools,
            toolsets=toolsets,
            instructions=instructions,
            model_settings=model_settings(self._settings),
            retries=self._settings.max_retries,
        )

    async def _stream(
        self,
        agent: Agent[TurnDeps, str],
        user_content: str | list[Any],
        history: list[dict[str, str]],
        limits: UsageLimits,
    ) -> AsyncIterator[AgentEvent]:
        import asyncio

        queue: asyncio.Queue[AgentEvent | None] = asyncio.Queue()
        seen_actions = len(self._deps.actions)
        seen_files = len(self._deps.files)

        async def on_events(_ctx: RunContext[TurnDeps], events: Any) -> None:
            nonlocal seen_actions, seen_files
            async for event in events:
                kind = getattr(event, "event_kind", "")
                tool_name = getattr(getattr(event, "part", None), "tool_name", None)
                if kind == "function_tool_call" and tool_name:
                    await queue.put(ToolStartEvent(tool_name))
                elif kind == "function_tool_result" and tool_name:
                    await queue.put(ToolEndEvent(tool_name))
                while len(self._deps.actions) > seen_actions:
                    await queue.put(ActionEvent(self._deps.actions[seen_actions]))
                    seen_actions += 1
                while len(self._deps.files) > seen_files:
                    await queue.put(FileEvent(self._deps.files[seen_files]))
                    seen_files += 1

        async def drive() -> None:
            try:
                async with agent.run_stream(
                    user_content,
                    message_history=to_model_history(history),
                    deps=self._deps,
                    usage_limits=limits,
                    event_stream_handler=on_events,
                ) as result:
                    async for text in result.stream_text(delta=True, debounce_by=None):
                        if text:
                            await queue.put(DeltaEvent(text))
                    output = await result.get_output()
                    await queue.put(DoneEvent(output if isinstance(output, str) else str(output)))
            finally:
                await queue.put(None)

        task = asyncio.create_task(drive())
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                yield item
            await task
        finally:
            if not task.done():
                task.cancel()


    async def _guard(
        self,
        stream: AsyncIterator[AgentEvent],
        user_content: str,
        history: list[dict[str, str]],
        instructions: str,
        limits: UsageLimits,
        *,
        recover: bool = True,
    ) -> AsyncIterator[AgentEvent]:
        gate = TextGate()
        shown = False
        async for event in stream:
            if isinstance(event, DeltaEvent):
                for chunk in gate.push(event.text):
                    shown = True
                    yield DeltaEvent(chunk)
                continue
            if not isinstance(event, DoneEvent):
                yield event
                continue
            tail = gate.finish()
            if tail:
                shown = True
                yield DeltaEvent(tail)
            raw = gate.raw or event.content
            if recover and not shown and is_leaked_tool_call(raw):
                recovered = self._recover(user_content, raw, history, instructions, limits)
                async for item in recovered:
                    yield item
                return
            content = event.content
            if is_leaked_tool_call(content):
                content = strip_leak(content)
            if not content.strip():
                content = "我没能把结果说清楚，请再问一次。"
                yield DeltaEvent(content)
            yield DoneEvent(content)

    async def _recover(
        self,
        user_content: str,
        raw: str,
        history: list[dict[str, str]],
        instructions: str,
        limits: UsageLimits,
    ) -> AsyncIterator[AgentEvent]:
        name = leaked_tool_name(raw) or ""
        spec = registry.get(name)
        if spec is None:
            text = "这次没有查成。你再说一次，我按记录回答。"
            yield DeltaEvent(text)
            yield DoneEvent(text)
            return
        yield ToolStartEvent(name)
        before_actions = len(self._deps.actions)
        before_files = len(self._deps.files)
        try:
            result = await spec.handler(self._deps.tool_ctx, {})
            note = await settle_tool_result(self._deps, result)
        except ToolError as exc:
            yield ToolEndEvent(name)
            yield DeltaEvent(str(exc))
            yield DoneEvent(str(exc))
            return
        except Exception:
            logger.exception("补救工具 %s 失败", name)
            yield ToolEndEvent(name)
            text = "查询失败了，请稍后再试。"
            yield DeltaEvent(text)
            yield DoneEvent(text)
            return
        yield ToolEndEvent(name)
        for action in self._deps.actions[before_actions:]:
            yield ActionEvent(action)
        for attachment in self._deps.files[before_files:]:
            yield FileEvent(attachment)
        follow = (
            "下面是刚刚查询到的结果。请直接用中文回答用户，不要输出任何工具标记。\n"
            f"用户原话：{user_content}\n"
            f"工具 {name} 返回：\n{note}"
        )
        agent = self._agent(chat_model(self._settings), [], [], instructions)
        async for event in self._guard(
            self._stream(agent, follow, history, limits),
            user_content,
            history,
            instructions,
            limits,
            recover=False,
        ):
            yield event


def _user_prompt(text: str, images: list[tuple[str, bytes]]) -> str | list[Any]:
    if not images:
        return text
    from pydantic_ai.messages import BinaryImage

    parts: list[Any] = [text or "请看这些图片。"]
    for media_type, data in images[:4]:
        kind = media_type if media_type.startswith("image/") else "image/jpeg"
        parts.append(BinaryImage(data=data, media_type=kind))
    return parts


def _retryable(exc: ModelHTTPError) -> bool:
    if exc.status_code in {429, 500, 502, 503, 504}:
        return True
    return "1305" in str(exc.body)


def _mcp_toolsets(urls: list[str]) -> list[Any]:
    if not urls:
        return []
    from pydantic_ai.mcp import MCPToolset

    return [MCPToolset(url) for url in urls]
