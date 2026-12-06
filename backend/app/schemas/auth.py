from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.user import UserRead

_PHONE_PATTERN = r"^1\d{10}$"


class RegisterRequest(BaseModel):
    phone: str = Field(min_length=11, max_length=11, pattern=_PHONE_PATTERN)
    password: str = Field(min_length=8, max_length=72)
    nickname: str = Field(min_length=1, max_length=64)


class LoginRequest(BaseModel):
    phone: str = Field(min_length=11, max_length=11, pattern=_PHONE_PATTERN)
    password: str = Field(min_length=1, max_length=72)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=8)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class AuthResponse(BaseModel):
    user: UserRead
    tokens: TokenPair
