from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol

# 知识库里可检索的实体类型
SourceType = str

SOURCE_JOURNAL = "journal"
SOURCE_RECIPE = "recipe"
SOURCE_CROCHET = "crochet"
SOURCE_TODO = "todo"


@dataclass(slots=True)
class Hit:
    """一条检索命中。

    这是检索层与工具层之间唯一的契约：换 FTS / 向量 / 混合排序都不该改动它，
    否则 P7 上向量时会连带改写所有工具。
    """

    source: SourceType
    id: uuid.UUID
    title: str
    snippet: str
    score: float
    occurred_on: date | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "source": self.source,
            "id": str(self.id),
            "title": self.title,
            "snippet": self.snippet,
        }
        if self.occurred_on:
            payload["date"] = self.occurred_on.isoformat()
        payload.update(self.extra)
        return payload


class Retriever(Protocol):
    """检索后端。当前只有全文实现；向量与混合排序按同一接口追加。"""

    async def search(
        self,
        user_id: uuid.UUID,
        query: str,
        *,
        sources: list[SourceType] | None = None,
        limit: int = 8,
    ) -> list[Hit]: ...
