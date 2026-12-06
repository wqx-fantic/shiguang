from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from typing import Any

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.todo import TodoCreate
from app.schemas.water import WaterEntryCreate

# 直接引具体模块而不是 app.services 包：后者会在包初始化阶段反向导入本模块，
# 形成循环。
from app.services.todo_service import TodoService
from app.services.water_service import WaterService

# 待确认动作的存活时间：够用户看清卡片再决定，又不至于隔天误触
PENDING_TTL_SECONDS = 15 * 60


@dataclass(slots=True)
class PendingAction:
    """模型提议、但必须由用户点确认才会落库的写操作。"""

    token: str
    tool: str
    title: str
    summary: str
    arguments: dict[str, Any]


def _key(user_id: uuid.UUID, token: str) -> str:
    return f"ai:action:{user_id}:{token}"


class PendingActionStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def put(self, user_id: uuid.UUID, action: PendingAction) -> None:
        await self._redis.set(
            _key(user_id, action.token),
            json.dumps(asdict(action), ensure_ascii=False),
            ex=PENDING_TTL_SECONDS,
        )

    async def take(self, user_id: uuid.UUID, token: str) -> PendingAction:
        """取出并删除，保证同一个 token 只能执行一次。"""
        raw = await self._redis.getdel(_key(user_id, token))
        if not raw:
            raise AppError("AI_ACTION_EXPIRED", "这条操作已过期或已执行，请重新发起", status=404)
        return PendingAction(**json.loads(raw))

    async def discard(self, user_id: uuid.UUID, token: str) -> None:
        await self._redis.delete(_key(user_id, token))


async def execute(
    action: PendingAction,
    *,
    user_id: uuid.UUID,
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
) -> dict[str, Any]:
    """执行已确认的动作。

    一律走既有 Service 而不是直接操作仓储，这样缓存失效、字段校验等
    业务规则和用户手动操作时完全一致。
    """
    args = action.arguments

    if action.tool == "create_todo":
        todo = await TodoService(session, redis, settings).create(
            user_id, TodoCreate(**args)
        )
        await session.commit()
        return {"kind": "todo", "id": str(todo.id), "title": todo.title}

    if action.tool == "log_water":
        entry = await WaterService(session, redis, settings).create(
            user_id, WaterEntryCreate(**args)
        )
        await session.commit()
        return {
            "kind": "water",
            "amount_ml": entry.amount_ml,
            "total_day_ml": entry.total_day_ml,
        }

    raise AppError("AI_ACTION_UNKNOWN", f"未知操作：{action.tool}", status=400)
