from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Collection, CrochetProject, JournalRecord, Recipe, Todo
from app.services.ai.retrieval.base import (
    SOURCE_CROCHET,
    SOURCE_JOURNAL,
    SOURCE_RECIPE,
    SOURCE_TODO,
    Hit,
    SourceType,
)
from app.services.ai.tokenize import to_tsquery_input
from app.services.ai.tools.base import SENSITIVE_JOURNAL_KINDS

SNIPPET_CHARS = 160


def _snippet(*parts: str | None) -> str:
    text = " ".join(p.strip() for p in parts if p and p.strip())
    return text[:SNIPPET_CHARS]


class FtsRetriever:
    """基于 Postgres tsvector 的全文检索。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def search(
        self,
        user_id: uuid.UUID,
        query: str,
        *,
        sources: list[SourceType] | None = None,
        limit: int = 8,
    ) -> list[Hit]:
        tokens = to_tsquery_input(query)
        if not tokens:
            return []

        wanted = set(sources or [SOURCE_JOURNAL, SOURCE_RECIPE, SOURCE_CROCHET, SOURCE_TODO])
        tsquery = func.websearch_to_tsquery("simple", tokens)

        hits: list[Hit] = []
        if SOURCE_JOURNAL in wanted:
            hits += await self._journal(user_id, tsquery, limit)
        if SOURCE_RECIPE in wanted or SOURCE_CROCHET in wanted:
            hits += await self._collections(user_id, tsquery, limit, wanted)
        if SOURCE_RECIPE in wanted:
            hits += await self._recipes(user_id, tsquery, limit)
        if SOURCE_CROCHET in wanted:
            hits += await self._crochet(user_id, tsquery, limit)
        if SOURCE_TODO in wanted:
            hits += await self._todo(user_id, tsquery, limit)

        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:limit]

    @staticmethod
    def _base(model: Any, user_id: uuid.UUID, tsquery: Any, limit: int) -> Select[Any]:
        rank = func.ts_rank(model.search_tsv, tsquery)
        return (
            select(model, rank.label("score"))
            .where(
                model.user_id == user_id,
                model.deleted_at.is_(None),
                model.search_tsv.op("@@")(tsquery),
            )
            .order_by(rank.desc())
            .limit(limit)
        )

    async def _journal(self, user_id: uuid.UUID, tsquery: Any, limit: int) -> list[Hit]:
        stmt = self._base(JournalRecord, user_id, tsquery, limit).where(
            JournalRecord.kind.notin_(tuple(SENSITIVE_JOURNAL_KINDS))
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            Hit(
                source=SOURCE_JOURNAL,
                id=record.id,
                title=record.title,
                snippet=_snippet(record.summary),
                score=float(score),
                occurred_on=record.record_date,
                extra={"kind": record.kind},
            )
            for record, score in rows
        ]

    async def _collections(
        self,
        user_id: uuid.UUID,
        tsquery: Any,
        limit: int,
        wanted: set[str],
    ) -> list[Hit]:
        kinds: list[str] = []
        if SOURCE_RECIPE in wanted:
            kinds.append("recipe")
        if SOURCE_CROCHET in wanted:
            kinds.append("crochet")
        # 全量检索时也带上 note
        if SOURCE_RECIPE in wanted and SOURCE_CROCHET in wanted:
            kinds.append("note")
        stmt = self._base(Collection, user_id, tsquery, limit).where(
            Collection.kind.in_(tuple(kinds))
        )
        rows = (await self._session.execute(stmt)).all()
        hits: list[Hit] = []
        for item, score in rows:
            source = {
                "recipe": SOURCE_RECIPE,
                "crochet": SOURCE_CROCHET,
            }.get(item.kind, SOURCE_RECIPE if item.kind == "note" else SOURCE_CROCHET)
            if item.kind == "note":
                source = SOURCE_RECIPE  # 归入广义收藏，工具枚举仍用 recipe/crochet
            hits.append(
                Hit(
                    source=source if item.kind in ("recipe", "crochet") else SOURCE_RECIPE,
                    id=item.id,
                    title=item.name,
                    snippet=_snippet(item.description),
                    score=float(score),
                    extra={"kind": item.kind, "status": item.status, "tags": item.tags or []},
                )
            )
        return hits

    async def _recipes(self, user_id: uuid.UUID, tsquery: Any, limit: int) -> list[Hit]:
        rows = (await self._session.execute(self._base(Recipe, user_id, tsquery, limit))).all()
        return [
            Hit(
                source=SOURCE_RECIPE,
                id=item.id,
                title=item.name,
                snippet=_snippet(item.description),
                score=float(score),
            )
            for item, score in rows
        ]

    async def _crochet(self, user_id: uuid.UUID, tsquery: Any, limit: int) -> list[Hit]:
        rows = (
            await self._session.execute(self._base(CrochetProject, user_id, tsquery, limit))
        ).all()
        return [
            Hit(
                source=SOURCE_CROCHET,
                id=item.id,
                title=item.name,
                snippet=_snippet(item.description, item.yarn_name, item.note),
                score=float(score),
                extra={"status": item.status, "tags": item.tags or []},
            )
            for item, score in rows
        ]

    async def _todo(self, user_id: uuid.UUID, tsquery: Any, limit: int) -> list[Hit]:
        rows = (await self._session.execute(self._base(Todo, user_id, tsquery, limit))).all()
        return [
            Hit(
                source=SOURCE_TODO,
                id=todo.id,
                title=todo.title,
                snippet=_snippet(todo.note),
                score=float(score),
                occurred_on=todo.due_date,
                extra={"done": todo.done, "priority": todo.priority},
            )
            for todo, score in rows
        ]
