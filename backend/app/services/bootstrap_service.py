from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import hash_password
from app.repositories import PreferenceRepository, UserRepository

logger = logging.getLogger(__name__)


async def ensure_default_user(session: AsyncSession, settings: Settings) -> None:
    cfg = settings.auth.default_user
    if not cfg.enabled:
        return

    phone = cfg.phone.strip()
    users = UserRepository(session)
    existing = await users.get_by_phone(phone)
    if existing is not None:
        return

    user = await users.create(
        cfg.nickname.strip(),
        hash_password(cfg.password),
        phone=phone,
    )
    await PreferenceRepository(session).ensure(user.id)
    logger.info("Seeded default user phone=%s nickname=%s", phone, cfg.nickname)
