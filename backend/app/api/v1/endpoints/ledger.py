from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Query, status

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.ledger import (
    LedgerAccountCreate,
    LedgerAccountRead,
    LedgerAccountUpdate,
    LedgerBookBundle,
    LedgerBookRead,
    LedgerBookUpdate,
    LedgerCategoryCreate,
    LedgerCategoryRead,
    LedgerCategoryUpdate,
    LedgerDayResponse,
    LedgerMonthSummary,
    LedgerTransactionCreate,
    LedgerTransactionRead,
    LedgerTransactionUpdate,
)
from app.services.ledger_service import LedgerService

router = APIRouter(prefix="/ledger", tags=["ledger"])


@router.get("/book", response_model=LedgerBookBundle)
async def get_book(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> LedgerBookBundle:
    return await LedgerService(session, redis, settings).ensure_book(user.id)


@router.put("/book", response_model=LedgerBookRead)
async def update_book(
    body: LedgerBookUpdate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> LedgerBookRead:
    return await LedgerService(session, redis, settings).update_book(user.id, body)


@router.post("/accounts", response_model=LedgerAccountRead, status_code=status.HTTP_201_CREATED)
async def create_account(
    body: LedgerAccountCreate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> LedgerAccountRead:
    return await LedgerService(session, redis, settings).create_account(user.id, body)


@router.patch("/accounts/{account_id}", response_model=LedgerAccountRead)
async def update_account(
    account_id: uuid.UUID,
    body: LedgerAccountUpdate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> LedgerAccountRead:
    return await LedgerService(session, redis, settings).update_account(
        user.id, account_id, body
    )


@router.delete("/accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    account_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await LedgerService(session, redis, settings).remove_account(user.id, account_id)


@router.post(
    "/categories", response_model=LedgerCategoryRead, status_code=status.HTTP_201_CREATED
)
async def create_category(
    body: LedgerCategoryCreate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> LedgerCategoryRead:
    return await LedgerService(session, redis, settings).create_category(user.id, body)


@router.patch("/categories/{category_id}", response_model=LedgerCategoryRead)
async def update_category(
    category_id: uuid.UUID,
    body: LedgerCategoryUpdate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> LedgerCategoryRead:
    return await LedgerService(session, redis, settings).update_category(
        user.id, category_id, body
    )


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await LedgerService(session, redis, settings).remove_category(user.id, category_id)


@router.post(
    "/transactions",
    response_model=LedgerTransactionRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_transaction(
    body: LedgerTransactionCreate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> LedgerTransactionRead:
    return await LedgerService(session, redis, settings).create_transaction(user.id, body)


@router.patch("/transactions/{txn_id}", response_model=LedgerTransactionRead)
async def update_transaction(
    txn_id: uuid.UUID,
    body: LedgerTransactionUpdate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> LedgerTransactionRead:
    return await LedgerService(session, redis, settings).update_transaction(
        user.id, txn_id, body
    )


@router.delete("/transactions/{txn_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    txn_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await LedgerService(session, redis, settings).remove_transaction(user.id, txn_id)


@router.get("/day/{day}", response_model=LedgerDayResponse)
async def day_view(
    day: date,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> LedgerDayResponse:
    return await LedgerService(session, redis, settings).day_view(user.id, day)


@router.get("/summary", response_model=LedgerMonthSummary)
async def month_summary(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
) -> LedgerMonthSummary:
    return await LedgerService(session, redis, settings).month_summary(user.id, year, month)
