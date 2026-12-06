from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CostLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    target: str | None
    tikhub_calls: int
    est_cost_usd: float
    cache_hit: bool
    request_id: str | None
    created_at: datetime


class CostLogSummary(BaseModel):
    total_operations: int
    total_tikhub_calls: int
    total_cost_usd: float
    cache_hits: int
    unit_cost_usd: float
