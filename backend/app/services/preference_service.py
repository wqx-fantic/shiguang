from __future__ import annotations

import secrets
import uuid
import re

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.repositories import PreferenceRepository
from app.schemas.preferences import (
    JournalCustomType,
    PreferencesRead,
    UpdateBottomTabs,
    UpdateJournalCustomTypes,
    UpdateJournalTypes,
    UpdateWaterGoal,
)

VALID_TAB_IDS = {
    "collection",
    "water",
    "home",
    "journal",
    "todo",
    "inspiration",
    # 兼容旧客户端短暂上报；服务端会在 ensure 时归一
    "crochet",
    "recipe",
}

SYSTEM_JOURNAL_IDS = {"diary", "water", "todo", "period", "intimacy"}
ICON_RE = re.compile(r"^[a-z0-9_]{1,40}$")
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{3,8}$")


class PreferenceService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    async def get(self, user_id: uuid.UUID) -> PreferencesRead:
        pref = await PreferenceRepository(self.session).ensure(user_id)
        return PreferencesRead.model_validate(pref)

    async def update_tabs(
        self, user_id: uuid.UUID, body: UpdateBottomTabs
    ) -> PreferencesRead:
        invalid = set(body.bottom_tab_ids) - VALID_TAB_IDS
        if invalid:
            raise AppError(
                "INVALID_TAB_IDS",
                f"包含无效菜单：{', '.join(sorted(invalid))}",
                status=400,
            )
        pref = await PreferenceRepository(self.session).ensure(user_id)
        pref.bottom_tab_ids = list(dict.fromkeys(body.bottom_tab_ids))
        return PreferencesRead.model_validate(pref)

    async def update_journal_types(
        self, user_id: uuid.UUID, body: UpdateJournalTypes
    ) -> PreferencesRead:
        pref = await PreferenceRepository(self.session).ensure(user_id)
        pref.journal_type_filters = [item.model_dump() for item in body.journal_type_filters]
        return PreferencesRead.model_validate(pref)

    async def update_journal_custom_types(
        self, user_id: uuid.UUID, body: UpdateJournalCustomTypes
    ) -> PreferencesRead:
        cleaned: list[dict] = []
        seen: set[str] = set()
        for item in body.journal_custom_types:
            type_id = item.id.strip()
            label = item.label.strip()
            icon = item.icon.strip()
            color = item.color.strip() or "#5B8A72"
            if not type_id.startswith("ct_") or type_id in SYSTEM_JOURNAL_IDS:
                raise AppError("INVALID_CUSTOM_TYPE", "自定义类型 id 非法", status=400)
            if type_id in seen:
                raise AppError("INVALID_CUSTOM_TYPE", "自定义类型 id 重复", status=400)
            if not label:
                raise AppError("INVALID_CUSTOM_TYPE", "类型名称不能为空", status=400)
            if not ICON_RE.match(icon):
                raise AppError("INVALID_CUSTOM_TYPE", "图标名不合法", status=400)
            if not COLOR_RE.match(color):
                raise AppError("INVALID_CUSTOM_TYPE", "颜色不合法", status=400)
            seen.add(type_id)
            cleaned.append(
                JournalCustomType(
                    id=type_id,
                    label=label[:40],
                    icon=icon,
                    color=color,
                    enabled=item.enabled,
                    template="note",
                ).model_dump()
            )
        pref = await PreferenceRepository(self.session).ensure(user_id)
        pref.journal_custom_types = cleaned
        return PreferencesRead.model_validate(pref)

    async def update_water_goal(
        self, user_id: uuid.UUID, body: UpdateWaterGoal
    ) -> PreferencesRead:
        pref = await PreferenceRepository(self.session).ensure(user_id)
        pref.water_goal_ml = body.water_goal_ml
        return PreferencesRead.model_validate(pref)


def new_custom_type_id() -> str:
    return f"ct_{secrets.token_hex(6)}"
