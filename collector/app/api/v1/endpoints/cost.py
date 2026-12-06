from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import (
    get_cost_log_service,
    get_session_factory,
    require_api_key,
)
from app.schemas.cost import CostLogRead, CostLogSummary
from app.services.cost_service import CostLogService
from sqlalchemy.ext.asyncio import async_sessionmaker

router = APIRouter(
    prefix="/cost-logs", tags=["cost"], dependencies=[Depends(require_api_key)]
)


def _service(
    session_factory: async_sessionmaker = Depends(get_session_factory),
    cost: CostLogService = Depends(get_cost_log_service),
) -> CostLogService:
    return cost


@router.get("", response_model=list[CostLogRead])
async def list_cost_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: CostLogService = Depends(_service),
) -> list[CostLogRead]:
    """TikHub 调用费用日志（估算费用 = 调用次数 × 单价）。"""
    return [CostLogRead.model_validate(l) for l in await service.list_logs(limit, offset)]


@router.get("/summary", response_model=CostLogSummary)
async def cost_summary(
    service: CostLogService = Depends(_service),
) -> CostLogSummary:
    """费用汇总：总调用次数 / 估算总费用 / 缓存命中数。"""
    return CostLogSummary.model_validate(await service.summary())
