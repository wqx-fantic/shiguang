from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.preferences import PreferencesRead


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nickname: str
    avatar_text: str
    phone: str | None
    email: str | None
    mode: str
    last_login_at: datetime | None


class UserUpdate(BaseModel):
    """个人资料修改：昵称 / 头像字符 / 修改密码。

    修改密码需同时提供 current_password 与 new_password（≥8 位）；
    两者都不填则不修改密码。
    """

    nickname: str | None = Field(default=None, min_length=1, max_length=64)
    avatar_text: str | None = Field(default=None, min_length=1, max_length=8)
    current_password: str | None = Field(default=None, min_length=1, max_length=72)
    new_password: str | None = Field(default=None, min_length=8, max_length=72)

    @model_validator(mode="after")
    def _check_password_pair(self) -> "UserUpdate":
        if self.new_password and not self.current_password:
            raise ValueError("修改密码需要填写当前密码")
        return self


class MeResponse(BaseModel):
    user: UserRead
    preferences: PreferencesRead
