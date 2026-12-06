from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.repositories import (
    CollectionRepository,
    JournalRepository,
    PreferenceRepository,
    SyncRepository,
    TodoRepository,
    WaterRepository,
)
from app.schemas.sync import ImportLocalRequest, ImportLocalResponse

JOURNAL_KINDS = {"diary", "period", "intimacy"}
CROCHET_STATUSES = {"draft", "in_progress", "completed", "archived"}


class SyncService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    async def import_local(
        self, user_id: uuid.UUID, body: ImportLocalRequest
    ) -> ImportLocalResponse:
        imported = 0
        skipped = 0
        sync = SyncRepository(self.session)

        for index, item in enumerate(body.payload.water_entries):
            external_id = str(item.get("id") or f"water-{index}")
            if await sync.exists(user_id, body.client_id, external_id):
                skipped += 1
                continue
            try:
                amount = int(item["amount"])
                if amount <= 0:
                    raise ValueError
                recorded_at = self._parse_datetime(item.get("time")) or datetime.now(UTC)
                await WaterRepository(self.session).create(
                    user_id, amount, recorded_at, str(item.get("note") or "")
                )
            except (KeyError, TypeError, ValueError):
                skipped += 1
                continue
            await sync.add(user_id, body.client_id, "water", external_id)
            imported += 1

        for index, item in enumerate(body.payload.todos):
            external_id = str(item.get("id") or f"todo-{index}")
            if await sync.exists(user_id, body.client_id, external_id):
                skipped += 1
                continue
            try:
                todo = await TodoRepository(self.session).create(
                    user_id,
                    str(item["title"]).strip(),
                    date.fromisoformat(str(item["due"])),
                    str(item.get("note") or ""),
                    str(item.get("priority") or "normal"),
                    str(item.get("tag") or ""),
                )
                todo.done = bool(item.get("done", False))
                created_at = self._parse_datetime(item.get("createdAt"))
                if created_at:
                    todo.created_at = created_at
            except (KeyError, TypeError, ValueError):
                skipped += 1
                continue
            await sync.add(user_id, body.client_id, "todo", external_id)
            imported += 1

        for index, item in enumerate(body.payload.crochet_projects):
            external_id = str(item.get("id") or f"crochet-{index}")
            if await sync.exists(user_id, body.client_id, external_id):
                skipped += 1
                continue
            status = str(item.get("status") or "in_progress")
            if status not in CROCHET_STATUSES:
                skipped += 1
                continue
            try:
                project = await CollectionRepository(self.session).create(
                    user_id,
                    name=str(item["name"]).strip(),
                    description=str(item.get("description") or ""),
                    kind="crochet",
                    status=status,
                    tags=list(item.get("tags") or []),
                    payload={
                        "yarn_name": item.get("yarnName"),
                        "color": item.get("color"),
                        "note": item.get("note"),
                    },
                    source={"platform": "legacy_sync"},
                )
                created_at = self._parse_datetime(item.get("updatedAt"))
                if created_at:
                    project.created_at = created_at
                    project.updated_at = created_at
            except (KeyError, TypeError, ValueError):
                skipped += 1
                continue
            await sync.add(user_id, body.client_id, "crochet", external_id)
            imported += 1

        for index, item in enumerate(body.payload.journal_records):
            external_id = str(item.get("id") or f"journal-{index}")
            if await sync.exists(user_id, body.client_id, external_id):
                skipped += 1
                continue
            kind = str(item.get("kind") or "")
            if kind not in JOURNAL_KINDS:
                skipped += 1
                continue
            try:
                await JournalRepository(self.session).create(
                    user_id,
                    kind,
                    date.fromisoformat(str(item["date"])),
                    str(item.get("title") or ""),
                    str(item.get("summary") or ""),
                    dict(item.get("payload") or {}),
                    self._parse_datetime(item.get("time")),
                )
            except (KeyError, TypeError, ValueError):
                skipped += 1
                continue
            await sync.add(user_id, body.client_id, "journal", external_id)
            imported += 1

        if body.payload.preferences:
            pref = await PreferenceRepository(self.session).ensure(user_id)
            if body.payload.preferences.bottom_tab_ids is not None:
                pref.bottom_tab_ids = body.payload.preferences.bottom_tab_ids
            if body.payload.preferences.journal_type_filters is not None:
                pref.journal_type_filters = [
                    item.model_dump() for item in body.payload.preferences.journal_type_filters
                ]

        return ImportLocalResponse(imported=imported, skipped=skipped)

    def _parse_datetime(self, value: Any) -> datetime | None:
        if isinstance(value, datetime):
            return value.replace(tzinfo=UTC) if value.tzinfo is None else value
        if not value:
            return None
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed
        except ValueError:
            return None
