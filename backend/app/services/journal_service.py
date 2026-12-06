from __future__ import annotations

import re
import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import (
    cache_delete,
    cache_get_json,
    cache_set_json,
    journal_marks_key,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.repositories import (
    JournalRepository,
    LedgerRepository,
    PreferenceRepository,
    TodoRepository,
    WaterRepository,
)
from app.schemas.journal import (
    JournalBodyUpsert,
    JournalBodyUpsertResponse,
    JournalCalendarDay,
    JournalCalendarResponse,
    JournalCustomCreate,
    JournalDayResponse,
    JournalDiaryCreate,
    JournalGroup,
    JournalListItem,
    JournalRecordRead,
)
from app.utils.time import day_bounds, local_time_label

KIND_META: dict[str, tuple[str, str]] = {
    "diary": ("日记", "edit_note"),
    "water": ("喝水", "water_drop"),
    "todo": ("待办", "check_circle"),
    "period": ("经期", "female"),
    "intimacy": ("爱爱", "favorite"),
    "ledger": ("记账", "payments"),
}
MOOD_LABELS = {
    "great": "超开心",
    "good": "还不错",
    "neutral": "一般",
    "low": "有点丧",
    "bad": "很糟糕",
}
GROUP_ORDER = ["body", "diary", "ledger", "water", "todo"]
# 日历类型条的展示顺序（与前端颜色一一对应）
CALENDAR_KIND_ORDER = ["diary", "water", "todo", "period", "intimacy", "ledger"]
FLOW_LABELS = {"light": "少", "medium": "中", "heavy": "多"}
PAIN_LABELS = {"none": "无不适", "mild": "轻微", "moderate": "明显", "severe": "严重"}


def _kind_sort_key(kind: str) -> int:
    try:
        return CALENDAR_KIND_ORDER.index(kind)
    except ValueError:
        return 100


class JournalService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    async def calendar(self, user_id: uuid.UUID, year: int, month: int) -> JournalCalendarResponse:
        key = journal_marks_key(user_id, year, month)
        cached = await cache_get_json(self.redis, key)
        if cached is not None:
            return JournalCalendarResponse.model_validate(cached)

        start = date(year, month, 1)
        end = date(year, month + 1, 1) - timedelta(days=1)
        pref = await PreferenceRepository(self.session).ensure(user_id)
        tz = pref.timezone
        enabled = self._enabled_kinds(
            pref.journal_type_filters, pref.journal_custom_types or []
        )

        # 记录类（日记/经期/爱爱）按日期聚合类型，并过滤被用户关闭的类型
        kinds_by_day: dict[date, set[str]] = defaultdict(set)
        for day, kind in await JournalRepository(self.session).list_kinds_between(
            user_id, start, end
        ):
            if kind in enabled:
                kinds_by_day[day].add(kind)

        start_utc, _ = day_bounds(start, tz)
        _, end_utc = day_bounds(end, tz)
        water_totals = await WaterRepository(self.session).totals_by_day(
            user_id, start_utc, end_utc, tz
        )
        if "water" in enabled:
            for day, _ in water_totals:
                kinds_by_day[day].add("water")
        todos = await TodoRepository(self.session).list_due_between(user_id, start, end)
        if "todo" in enabled:
            for todo in todos:
                kinds_by_day[todo.due_date].add("todo")

        ledger_dates = await LedgerRepository(self.session).dates_with_txns(
            user_id, start_utc, end_utc
        )
        for day in ledger_dates:
            kinds_by_day[day].add("ledger")

        kind_dates = [
            JournalCalendarDay(
                date=day,
                kinds=sorted(kinds_by_day[day], key=_kind_sort_key),
            )
            for day in sorted(kinds_by_day)
            if kinds_by_day[day]
        ]

        response = JournalCalendarResponse(
            year=year,
            month=month,
            marked_dates=sorted(day.isoformat() for day in kinds_by_day),
            kind_dates=kind_dates,
        )
        await cache_set_json(self.redis, key, response.model_dump(mode="json"), ttl=60)
        return response

    async def day_view(self, user_id: uuid.UUID, day: date) -> JournalDayResponse:
        pref = await PreferenceRepository(self.session).ensure(user_id)
        tz = pref.timezone
        enabled = self._enabled_kinds(
            pref.journal_type_filters, pref.journal_custom_types or []
        )

        records = await JournalRepository(self.session).list_by_date(user_id, day)
        start, end = day_bounds(day, tz)
        water_entries = await WaterRepository(self.session).list_between(user_id, start, end)
        todos = await TodoRepository(self.session).list(user_id, due_date=day)

        items: list[JournalListItem] = []
        for record in records:
            if record.kind not in enabled:
                continue
            time_label = (
                local_time_label(record.recorded_at, tz) if record.recorded_at else ""
            )
            items.append(
                JournalListItem(
                    id=str(record.id),
                    kind=record.kind,
                    date=day,
                    title=self._record_title(record),
                    summary=self._record_summary(record),
                    time_label=time_label,
                    source_id=record.id,
                    route=f"/journal/entry/{record.id}",
                    display_group="body"
                    if record.kind in ("period", "intimacy")
                    else record.kind,
                )
            )

        if "water" in enabled:
            for entry in water_entries:
                items.append(
                    JournalListItem(
                        id=f"water-{entry.id}",
                        kind="water",
                        date=day,
                        title=f"喝水 {entry.amount_ml} ml",
                        summary=entry.note or "饮水记录",
                        time_label=local_time_label(entry.recorded_at, tz),
                        source_id=entry.id,
                        display_group="water",
                    )
                )

        if "todo" in enabled:
            for todo in todos:
                items.append(
                    JournalListItem(
                        id=f"todo-{todo.id}",
                        kind="todo",
                        date=day,
                        title=todo.title,
                        summary="已完成" if todo.done else (todo.note or "待办事项"),
                        time_label="完成"
                        if todo.done
                        else ("高优先级" if todo.priority == "high" else "待处理"),
                        source_id=todo.id,
                        display_group="todo",
                    )
                )

        ledger_rows = await LedgerRepository(self.session).list_between(user_id, start, end)
        if ledger_rows:
            accounts = {
                a.id: a
                for a in await LedgerRepository(self.session).list_accounts(ledger_rows[0].book_id)
            }
            categories = {
                c.id: c
                for c in await LedgerRepository(self.session).list_categories(
                    ledger_rows[0].book_id
                )
            }
            for row in ledger_rows:
                cat = categories.get(row.category_id)
                acc = accounts.get(row.account_id)
                yuan = row.amount_cents / 100
                sign = "-" if row.direction == "expense" else "+"
                cat_name = cat.name if cat else "记账"
                acc_name = acc.name if acc else ""
                items.append(
                    JournalListItem(
                        id=f"ledger-{row.id}",
                        kind="ledger",
                        date=day,
                        title=f"{cat_name} {sign}{yuan:.2f}",
                        summary=acc_name + (f" · {row.note}" if row.note else ""),
                        time_label=local_time_label(row.occurred_at, tz),
                        source_id=row.id,
                        route=None,
                        display_group="ledger",
                    )
                )

        items.sort(key=lambda item: (item.time_label == "", item.time_label))
        custom_meta = {
            str(item.get("id")): (str(item.get("label") or "自定义"), str(item.get("icon") or "edit_note"))
            for item in (pref.journal_custom_types or [])
            if item.get("id")
        }
        groups = self._build_groups(items, custom_meta)
        return JournalDayResponse(date=day, groups=groups)

    async def add_diary(
        self, user_id: uuid.UUID, day: date, body: JournalDiaryCreate
    ) -> JournalRecordRead:
        recorded_at = body.recorded_at or datetime.now(UTC)
        if recorded_at.tzinfo is None:
            recorded_at = recorded_at.replace(tzinfo=UTC)
        content = body.content or ""
        # 富文本正文落库：summary 存纯文本（供列表展示），payload 保留 HTML
        summary = re.sub(r"<[^>]*>", "", content)
        record = await JournalRepository(self.session).create(
            user_id,
            "diary",
            day,
            body.title.strip(),
            summary.strip(),
            {"mood": body.mood, "content": content},
            recorded_at,
        )
        await self._invalidate(user_id, day)
        return JournalRecordRead.model_validate(record)

    async def add_custom(
        self, user_id: uuid.UUID, day: date, body: JournalCustomCreate
    ) -> JournalRecordRead:
        pref = await PreferenceRepository(self.session).ensure(user_id)
        custom_types = {
            str(item.get("id")): item
            for item in (pref.journal_custom_types or [])
            if item.get("id") and item.get("enabled", True)
        }
        type_meta = custom_types.get(body.type_id)
        if type_meta is None:
            raise AppError("CUSTOM_TYPE_NOT_FOUND", "自定义类型不存在或已关闭", status=404)

        recorded_at = body.recorded_at or datetime.now(UTC)
        if recorded_at.tzinfo is None:
            recorded_at = recorded_at.replace(tzinfo=UTC)
        content = body.content or ""
        summary = re.sub(r"<[^>]*>", "", content).strip()
        title = body.title.strip() or str(type_meta.get("label") or "自定义记录")
        record = await JournalRepository(self.session).create(
            user_id,
            body.type_id,
            day,
            title[:200],
            summary[:500],
            {
                "template": type_meta.get("template") or "note",
                "content": content,
                "customTypeId": body.type_id,
            },
            recorded_at,
        )
        await self._invalidate(user_id, day)
        return JournalRecordRead.model_validate(record)

    async def upsert_body(
        self, user_id: uuid.UUID, day: date, body: JournalBodyUpsert
    ) -> JournalBodyUpsertResponse:
        repo = JournalRepository(self.session)
        await repo.soft_delete_body_for_date(user_id, day)
        records = []
        now = datetime.now(UTC)
        if body.period:
            payload = {
                "periodStart": body.period_start,
                "flow": body.flow,
                "pain": body.pain,
                "symptoms": body.symptoms,
            }
            record = await repo.create(
                user_id,
                "period",
                day,
                "经期开始" if body.period_start else "经期中",
                self._period_summary(body),
                payload,
                now,
            )
            records.append(record)
        if body.intimacy:
            payload = {"protection": body.protection, "note": body.intimacy_note}
            record = await repo.create(
                user_id,
                "intimacy",
                day,
                "爱爱",
                self._intimacy_summary(body),
                payload,
                now,
            )
            records.append(record)
        await self._invalidate(user_id, day)
        return JournalBodyUpsertResponse(
            records=[JournalRecordRead.model_validate(record) for record in records]
        )

    async def get_record(self, user_id: uuid.UUID, record_id: uuid.UUID) -> JournalRecordRead:
        record = await JournalRepository(self.session).get_for_user(user_id, record_id)
        if record is None:
            raise AppError("JOURNAL_RECORD_NOT_FOUND", "记录不存在", status=404)
        return JournalRecordRead.model_validate(record)

    async def remove_record(self, user_id: uuid.UUID, record_id: uuid.UUID) -> None:
        record = await JournalRepository(self.session).get_for_user(user_id, record_id)
        if record is None:
            raise AppError("JOURNAL_RECORD_NOT_FOUND", "记录不存在", status=404)
        day = record.record_date
        await JournalRepository(self.session).soft_delete(record)
        await self._invalidate(user_id, day)

    async def _invalidate(self, user_id: uuid.UUID, day: date) -> None:
        await cache_delete(self.redis, journal_marks_key(user_id, day.year, day.month))

    def _enabled_kinds(
        self, filters: list[dict], custom_types: list[dict] | None = None
    ) -> set[str]:
        """从筛选偏好推导启用的记录类型。

        规则：只把「显式 enabled=false」的类型排除；未出现在偏好里的系统类型
        一律视为启用。自定义类型以 journal_custom_types 为准。
        """
        enabled = set(KIND_META)
        if filters:
            for item in filters:
                if item.get("enabled") is False and item.get("id") in enabled:
                    enabled.discard(item["id"])
        for item in custom_types or []:
            type_id = item.get("id")
            if not type_id:
                continue
            if item.get("enabled", True):
                enabled.add(str(type_id))
            else:
                enabled.discard(str(type_id))
        return enabled or set(KIND_META)

    def _record_title(self, record) -> str:
        if record.kind == "period":
            return "经期开始" if record.payload.get("periodStart") else "经期中"
        # 仅选心情的日记：无标题时以心情文案兜底
        if record.kind == "diary" and not record.title:
            return MOOD_LABELS.get(record.payload.get("mood"), "日记")
        return record.title

    def _record_summary(self, record) -> str:
        if record.kind == "period":
            parts: list[str] = []
            flow = record.payload.get("flow")
            if flow:
                parts.append(f"流量{FLOW_LABELS.get(flow, flow)}")
            pain = record.payload.get("pain")
            if pain and pain != "none":
                parts.append(PAIN_LABELS.get(pain, pain))
            symptoms = record.payload.get("symptoms") or []
            if symptoms:
                parts.append("、".join(symptoms))
            return " · ".join(parts) or "已记录"
        if record.kind == "intimacy":
            parts = []
            if record.payload.get("protection") is not None:
                parts.append("有保护" if record.payload["protection"] else "无保护")
            if record.payload.get("note"):
                parts.append(str(record.payload["note"]))
            return " · ".join(parts) or "已记录"
        return record.summary

    def _period_summary(self, body: JournalBodyUpsert) -> str:
        parts: list[str] = []
        if body.flow:
            parts.append(f"流量{FLOW_LABELS.get(body.flow, body.flow)}")
        if body.pain and body.pain != "none":
            parts.append(PAIN_LABELS.get(body.pain, body.pain))
        if body.symptoms:
            parts.append("、".join(body.symptoms))
        return " · ".join(parts) or "已记录"

    def _intimacy_summary(self, body: JournalBodyUpsert) -> str:
        parts: list[str] = []
        if body.protection is not None:
            parts.append("有保护" if body.protection else "无保护")
        if body.intimacy_note:
            parts.append(body.intimacy_note)
        return " · ".join(parts) or "已记录"

    def _build_groups(
        self,
        items: list[JournalListItem],
        custom_meta: dict[str, tuple[str, str]] | None = None,
    ) -> list[JournalGroup]:
        custom_meta = custom_meta or {}
        grouped: dict[str, list[JournalListItem]] = {}
        for item in items:
            grouped.setdefault(item.display_group, []).append(item)
        result: list[JournalGroup] = []
        ordered = list(GROUP_ORDER) + [
            key for key in grouped if key not in GROUP_ORDER and key != "body"
        ]
        for kind in ordered:
            if kind not in grouped:
                continue
            if kind == "body":
                label, icon = "身体", "spa"
            elif kind in KIND_META:
                label, icon = KIND_META[kind]
            elif kind in custom_meta:
                label, icon = custom_meta[kind]
            else:
                label, icon = "自定义", "edit_note"
            result.append(JournalGroup(kind=kind, label=label, icon=icon, items=grouped[kind]))
        return result