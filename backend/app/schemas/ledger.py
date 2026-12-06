from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


LedgerDirection = Literal["expense", "income"]
LedgerCategoryDirection = Literal["expense", "income", "both"]
LedgerAccountType = Literal["cash", "bank", "ewallet", "other"]


class LedgerBookRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    currency: str
    is_default: bool


class LedgerBookUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)


class LedgerAccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    book_id: uuid.UUID
    name: str
    icon: str
    account_type: str
    opening_balance_cents: int
    sort_order: int
    is_default: bool


class LedgerAccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    icon: str = Field(default="account_balance_wallet", min_length=1, max_length=40)
    account_type: LedgerAccountType = "cash"
    opening_balance_cents: int = Field(default=0, ge=-1_000_000_000_00, le=1_000_000_000_00)
    is_default: bool = False


class LedgerAccountUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    icon: str | None = Field(default=None, min_length=1, max_length=40)
    account_type: LedgerAccountType | None = None
    opening_balance_cents: int | None = Field(default=None, ge=-1_000_000_000_00, le=1_000_000_000_00)
    is_default: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=9999)


class LedgerCategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    book_id: uuid.UUID
    name: str
    icon: str
    color: str
    direction: str
    parent_id: uuid.UUID | None
    sort_order: int


class LedgerCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    icon: str = Field(default="category", min_length=1, max_length=40)
    color: str = Field(default="#5B8A72", min_length=4, max_length=16)
    direction: LedgerCategoryDirection
    parent_id: uuid.UUID | None = None


class LedgerCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    icon: str | None = Field(default=None, min_length=1, max_length=40)
    color: str | None = Field(default=None, min_length=4, max_length=16)
    direction: LedgerCategoryDirection | None = None
    sort_order: int | None = Field(default=None, ge=0, le=9999)


class LedgerTransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    book_id: uuid.UUID
    account_id: uuid.UUID
    category_id: uuid.UUID
    direction: str
    amount_cents: int
    occurred_at: datetime
    note: str
    created_at: datetime
    # enriched
    account_name: str | None = None
    category_name: str | None = None
    category_icon: str | None = None
    category_color: str | None = None


class LedgerTransactionCreate(BaseModel):
    amount_cents: int = Field(gt=0, le=1_000_000_000_00)
    direction: LedgerDirection
    account_id: uuid.UUID
    category_id: uuid.UUID
    occurred_at: datetime | None = None
    note: str = Field(default="", max_length=500)


class LedgerTransactionUpdate(BaseModel):
    amount_cents: int | None = Field(default=None, gt=0, le=1_000_000_000_00)
    direction: LedgerDirection | None = None
    account_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    occurred_at: datetime | None = None
    note: str | None = Field(default=None, max_length=500)


class LedgerDayResponse(BaseModel):
    date: date
    expense_cents: int
    income_cents: int
    items: list[LedgerTransactionRead]


class LedgerMonthSummary(BaseModel):
    year: int
    month: int
    expense_cents: int
    income_cents: int
    balance_cents: int


class LedgerBookBundle(BaseModel):
    book: LedgerBookRead
    accounts: list[LedgerAccountRead]
    categories: list[LedgerCategoryRead]
