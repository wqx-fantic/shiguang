"""模型有时不走工具接口，而把内部调用记号写进正文。这里识别并丢掉它。"""

from __future__ import annotations

import re

# DeepSeek 的记号是 <|DSML|…>，竖线也可能是全角，中间还可能被拆开空格。
_LEAK = re.compile(r"<\s*(?:[|｜]\s*)*DSML\b", re.IGNORECASE)
_INVOKE = re.compile(
    r"invoke[\s\S]{0,120}?name\s*=\s*[\"']([A-Za-z0-9_]+)[\"']",
    re.IGNORECASE,
)
_TAG = re.compile(r"</?\s*(?:[|｜]\s*)*DSML\b[^>]*>", re.IGNORECASE)

# 模型自造的名字，映射到我们真正注册的工具。
_ALIASES = {
    "get_water_intake": "get_water_stats",
    "get_water": "get_water_stats",
    "water_intake": "get_water_stats",
    "query_water": "get_water_stats",
    "check_water": "get_water_stats",
    "log_water_intake": "log_water",
    "add_water": "log_water",
    "create_task": "create_todo",
    "add_todo": "create_todo",
    "get_todo": "get_todos",
    "list_todos": "get_todos",
}


def is_leaked_tool_call(text: str) -> bool:
    return bool(_LEAK.search(text or ""))


def leaked_tool_name(text: str) -> str | None:
    if not is_leaked_tool_call(text):
        return None
    match = _INVOKE.search(text)
    if match is None:
        return None
    raw = match.group(1)
    return _ALIASES.get(raw, raw)


def strip_leak(text: str) -> str:
    if not text or not is_leaked_tool_call(text):
        return text
    return _TAG.sub("", text).strip()


class TextGate:
    """开头像工具记号时先攒着，确认后再决定给不给用户看。"""

    def __init__(self) -> None:
        self.raw = ""
        self._held = ""
        self.hiding = False

    def push(self, text: str) -> list[str]:
        self.raw += text
        if self.hiding or is_leaked_tool_call(self.raw):
            self.hiding = True
            self._held = ""
            return []
        self._held += text
        if self._held.lstrip().startswith("<") and ">" not in self._held and len(self._held) < 180:
            return []
        chunk = self._held
        self._held = ""
        return [chunk] if chunk else []

    def finish(self) -> str:
        if self.hiding or is_leaked_tool_call(self.raw):
            self.hiding = True
            self._held = ""
            return ""
        chunk = self._held
        self._held = ""
        return chunk
