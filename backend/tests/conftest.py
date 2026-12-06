from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from app.main import app
from app.models import (
    AiConversation,
    AiFile,
    AiMessage,
    CrochetProject,
    CrochetProjectImage,
    JournalRecord,
    Recipe,
    RefreshToken,
    SyncImportLog,
    Todo,
    User,
    UserPreference,
    WaterEntry,
)


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient]:
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac


@pytest.fixture
async def user(client: AsyncClient) -> dict:
    phone = f"139{uuid.uuid4().int % 100_000_000:08d}"
    password = "Password123!"
    response = await client.post(
        "/api/v1/auth/register",
        json={"phone": phone, "password": password, "nickname": "测试用户"},
    )
    assert response.status_code == 201, response.text
    data = response.json()
    result = {
        "client": client,
        "phone": phone,
        "password": password,
        "headers": {"Authorization": f"Bearer {data['tokens']['access_token']}"},
        "user_id": data["user"]["id"],
    }
    yield result
    await _cleanup_user(result["user_id"])


async def _cleanup_user(user_id: str) -> None:
    async with app.state.session_factory() as session:
        uid = uuid.UUID(user_id)
        project_ids = select(CrochetProject.id).where(CrochetProject.user_id == uid)
        await session.execute(
            delete(CrochetProjectImage).where(CrochetProjectImage.project_id.in_(project_ids))
        )
        await session.execute(delete(CrochetProject).where(CrochetProject.user_id == uid))
        await session.execute(delete(Recipe).where(Recipe.user_id == uid))
        await session.execute(delete(WaterEntry).where(WaterEntry.user_id == uid))
        await session.execute(delete(Todo).where(Todo.user_id == uid))
        await session.execute(delete(JournalRecord).where(JournalRecord.user_id == uid))
        await session.execute(delete(SyncImportLog).where(SyncImportLog.user_id == uid))
        await session.execute(delete(AiMessage).where(AiMessage.user_id == uid))
        await session.execute(delete(AiFile).where(AiFile.user_id == uid))
        await session.execute(delete(AiConversation).where(AiConversation.user_id == uid))
        await session.execute(delete(RefreshToken).where(RefreshToken.user_id == uid))
        await session.execute(delete(UserPreference).where(UserPreference.user_id == uid))
        await session.execute(delete(User).where(User.id == uid))
        await session.commit()
