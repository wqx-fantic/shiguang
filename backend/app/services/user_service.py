from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import hash_password, verify_password
from app.models import User
from app.repositories import UserRepository
from app.schemas.user import UserUpdate


class UserService:
    """个人资料：昵称 / 头像字符 / 修改密码。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = UserRepository(session)

    async def update_profile(self, user: User, body: UserUpdate) -> User:
        password_hash: str | None = None
        if body.new_password:
            if not body.current_password:
                raise AppError(
                    "CURRENT_PASSWORD_REQUIRED", "修改密码需要填写当前密码", status=400
                )
            if not verify_password(body.current_password, user.password_hash):
                raise AppError("CURRENT_PASSWORD_WRONG", "当前密码不正确", status=400)
            password_hash = hash_password(body.new_password)

        await self.repo.update_profile(
            user,
            nickname=body.nickname,
            avatar_text=body.avatar_text,
            password_hash=password_hash,
        )
        await self.session.commit()
        await self.session.refresh(user)
        return user
