from __future__ import annotations

import asyncio
import json
import logging
import random
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import AISettings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

# 智谱侧「模型访问量过大」，免费额度上很常见，退避重试通常能过
BUSY_CODE = "1305"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


@dataclass(slots=True)
class ToolCall:
    id: str
    name: str
    arguments: str

    def parsed_arguments(self) -> dict[str, Any]:
        if not self.arguments.strip():
            return {}
        try:
            parsed = json.loads(self.arguments)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}


@dataclass(slots=True)
class Completion:
    """一轮模型输出。content 与 tool_calls 可能同时非空。"""

    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str = "stop"

    def to_message(self) -> dict[str, Any]:
        message: dict[str, Any] = {"role": "assistant", "content": self.content}
        if self.tool_calls:
            message["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {"name": call.name, "arguments": call.arguments},
                }
                for call in self.tool_calls
            ]
        return message


@dataclass(slots=True)
class TextDelta:
    text: str


@dataclass(slots=True)
class CompletionDone:
    completion: Completion


StreamEvent = TextDelta | CompletionDone


class _ToolCallBuffer:
    """按 index 聚合流式 tool_call 分片。

    实测智谱多数情况下一个分片就给全，但协议允许 arguments 跨分片续传，
    这里按 OpenAI 兼容语义统一累加，避免偶发的截断参数。
    """

    def __init__(self) -> None:
        self._slots: dict[int, dict[str, str]] = {}

    def absorb(self, chunks: list[dict[str, Any]]) -> None:
        for chunk in chunks:
            index = chunk.get("index", 0)
            slot = self._slots.setdefault(index, {"id": "", "name": "", "arguments": ""})
            if chunk.get("id"):
                slot["id"] = chunk["id"]
            function = chunk.get("function") or {}
            if function.get("name"):
                slot["name"] = function["name"]
            if function.get("arguments"):
                slot["arguments"] += function["arguments"]

    def build(self) -> list[ToolCall]:
        return [
            ToolCall(id=slot["id"], name=slot["name"], arguments=slot["arguments"])
            for _, slot in sorted(self._slots.items())
            if slot["name"]
        ]


class ZhipuClient:
    """智谱开放平台 chat/completions 的最小封装。

    只覆盖本项目用到的部分：流式增量、function calling、限流退避。
    """

    def __init__(self, settings: AISettings) -> None:
        self._settings = settings

    @property
    def settings(self) -> AISettings:
        return self._settings

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._settings.api_key.get_secret_value()}",
            "Content-Type": "application/json",
        }

    def _payload(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None,
        stream: bool,
        model: str | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model or self._settings.chat_model,
            "messages": messages,
            "max_tokens": self._settings.max_output_tokens,
        }
        if stream:
            payload["stream"] = True
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        # 带不带工具都显式关思维链——实测它不影响工具调用准确率，只拖慢首字。
        # 不传这个字段等于用服务端默认（开），比显式开还慢，所以必须显式声明。
        if not self._settings.enable_thinking:
            payload["thinking"] = {"type": "disabled"}
        return payload

    def _resolve_models(self, model: str | None) -> list[str]:
        """主模型 + 可选回退（跳过与主模型相同的名字）。"""
        primary = model or self._settings.chat_model
        models = [primary]
        fallback = (self._settings.chat_model_fallback or "").strip()
        if fallback and fallback != primary:
            models.append(fallback)
        return models

    async def _backoff(self, attempt: int) -> None:
        # 指数退避 + 抖动，避免多个会话同时重试再次撞上限流
        await asyncio.sleep(min(2**attempt, 8) * (0.5 + random.random()))

    @staticmethod
    def _raise_upstream(error: dict[str, Any]) -> None:
        raise AppError("AI_UPSTREAM_ERROR", f"AI 服务返回错误：{error.get('message')}", status=502)

    @staticmethod
    def _busy(last_error: str) -> AppError:
        return AppError(
            "AI_UPSTREAM_BUSY", f"AI 服务暂时不可用（{last_error}），请稍后再试", status=503
        )

    async def _request_json(
        self, client: httpx.AsyncClient, payload: dict[str, Any]
    ) -> dict[str, Any]:
        url = f"{self._settings.base_url.rstrip('/')}/chat/completions"
        models = self._resolve_models(payload.get("model"))
        last_error = "未知错误"

        for model_index, model in enumerate(models):
            payload = {**payload, "model": model}
            if model_index:
                logger.warning("AI 主模型不可用，回退到 %s", model)
            for attempt in range(self._settings.max_retries + 1):
                if attempt:
                    await self._backoff(attempt)
                try:
                    response = await client.post(url, json=payload, headers=self._headers())
                except httpx.HTTPError as exc:
                    last_error = f"网络异常：{exc}"
                    logger.warning("AI 请求失败（第 %s 次）：%s", attempt + 1, exc)
                    continue

                if response.status_code in RETRYABLE_STATUS:
                    last_error = f"上游返回 {response.status_code}"
                    logger.warning("AI 请求被限流（第 %s 次）：%s", attempt + 1, last_error)
                    continue

                data = self._decode(response)
                if error := data.get("error"):
                    # 限流在智谱这里是 200 响应体内的 error，状态码看不出来
                    if str(error.get("code")) == BUSY_CODE:
                        last_error = error.get("message", "模型繁忙")
                        logger.warning("AI 模型繁忙（第 %s 次）", attempt + 1)
                        continue
                    self._raise_upstream(error)
                if response.status_code >= 400:
                    raise AppError(
                        "AI_UPSTREAM_ERROR", f"AI 服务返回 {response.status_code}", status=502
                    )
                return data

        raise self._busy(last_error)

    async def _open_stream(
        self, client: httpx.AsyncClient, payload: dict[str, Any]
    ) -> httpx.Response:
        """返回已确认可读的流式响应，调用方负责 aclose。"""
        url = f"{self._settings.base_url.rstrip('/')}/chat/completions"
        models = self._resolve_models(payload.get("model"))
        last_error = "未知错误"

        for model_index, model in enumerate(models):
            payload = {**payload, "model": model}
            if model_index:
                logger.warning("AI 流式主模型不可用，回退到 %s", model)
            for attempt in range(self._settings.max_retries + 1):
                if attempt:
                    await self._backoff(attempt)

                request = client.build_request(
                    "POST", url, json=payload, headers=self._headers()
                )
                try:
                    response = await client.send(request, stream=True)
                except httpx.HTTPError as exc:
                    last_error = f"网络异常：{exc}"
                    logger.warning("AI 流式请求失败（第 %s 次）：%s", attempt + 1, exc)
                    continue

                if response.status_code in RETRYABLE_STATUS:
                    body = (await response.aread()).decode("utf-8", errors="replace")[:200]
                    await response.aclose()
                    last_error = f"上游返回 {response.status_code}"
                    if body:
                        last_error = f"{last_error}：{body}"
                    logger.warning("AI 流式请求被限流（第 %s 次）：%s", attempt + 1, last_error)
                    continue

                if response.status_code >= 400:
                    await response.aread()
                    data = self._decode(response)
                    await response.aclose()
                    self._raise_upstream(data.get("error") or {})

                return response

        raise self._busy(last_error)

    @staticmethod
    def _decode(response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError:
            return {"error": {"message": f"响应不是合法 JSON（HTTP {response.status_code}）"}}
        return data if isinstance(data, dict) else {}

    async def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
    ) -> Completion:
        payload = self._payload(messages, tools=tools, stream=False, model=model)
        timeout = httpx.Timeout(self._settings.request_timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout) as client:
            data = await self._request_json(client, payload)

        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        return Completion(
            content=message.get("content") or "",
            tool_calls=[
                ToolCall(
                    id=call.get("id", ""),
                    name=(call.get("function") or {}).get("name", ""),
                    arguments=(call.get("function") or {}).get("arguments", "") or "",
                )
                for call in message.get("tool_calls") or []
            ],
            finish_reason=choice.get("finish_reason") or "stop",
        )

    async def stream(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
    ) -> AsyncIterator[StreamEvent]:
        """逐字吐出 content，结束时给出聚合好的整轮结果。

        reasoning_content 一概丢弃：默认配置下不会产生，即便开了思维链
        也不该把模型的内部推演摆到用户界面上。
        """
        payload = self._payload(messages, tools=tools, stream=True, model=model)
        timeout = httpx.Timeout(self._settings.request_timeout_seconds)

        buffer = _ToolCallBuffer()
        content_parts: list[str] = []
        finish_reason = "stop"

        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await self._open_stream(client, payload)
            try:
                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line.startswith("data:"):
                        continue
                    body = line[5:].strip()
                    if not body or body == "[DONE]":
                        continue

                    try:
                        chunk = json.loads(body)
                    except json.JSONDecodeError:
                        logger.warning("AI 流返回无法解析的分片：%s", body[:200])
                        continue

                    if error := chunk.get("error"):
                        raise AppError(
                            "AI_UPSTREAM_ERROR",
                            f"AI 服务中断：{error.get('message')}",
                            status=502,
                        )

                    choice = (chunk.get("choices") or [{}])[0]
                    if reason := choice.get("finish_reason"):
                        finish_reason = reason

                    delta = choice.get("delta") or {}
                    if text := delta.get("content"):
                        content_parts.append(text)
                        yield TextDelta(text)
                    if calls := delta.get("tool_calls"):
                        buffer.absorb(calls)
            finally:
                await response.aclose()

        yield CompletionDone(
            Completion(
                content="".join(content_parts),
                tool_calls=buffer.build(),
                finish_reason=finish_reason,
            )
        )
