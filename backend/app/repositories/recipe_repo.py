from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Recipe


class RecipeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_recipes(self, user_id: uuid.UUID) -> list[Recipe]:
        stmt = (
            select(Recipe)
            .where(Recipe.user_id == user_id, Recipe.deleted_at.is_(None))
            .order_by(Recipe.updated_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def create(
        self,
        user_id: uuid.UUID,
        *,
        name: str,
        description: str = "",
    ) -> Recipe:
        recipe = Recipe(
            user_id=user_id,
            name=name,
            description=description,
            cover_url=None,
            images=[],
            payload={},
            source={"platform": "manual"},
        )
        self.session.add(recipe)
        await self.session.flush()
        return recipe

    async def get(self, user_id: uuid.UUID, recipe_id: uuid.UUID) -> Recipe | None:
        stmt = select(Recipe).where(
            Recipe.id == recipe_id,
            Recipe.user_id == user_id,
            Recipe.deleted_at.is_(None),
        )
        return (await self.session.scalars(stmt)).first()

    async def update(
        self,
        recipe: Recipe,
        name: str | None,
        description: str | None,
        payload: dict | None,
    ) -> Recipe:
        if name is not None:
            recipe.name = name
        if description is not None:
            recipe.description = description
        if payload is not None:
            recipe.payload = payload
        recipe.updated_at = datetime.now(UTC)
        return recipe

    async def remove_image(self, recipe: Recipe, index: int) -> bool:
        """按数组下标删除菜谱图片；封面被删时回退到首图。"""
        images = list(recipe.images or [])
        if not (0 <= index < len(images)):
            return False
        removed = images.pop(index)
        if removed.get("url") and recipe.cover_url == removed.get("url"):
            recipe.cover_url = images[0].get("url") if images else None
        recipe.images = images
        recipe.updated_at = datetime.now(UTC)
        return True

    async def soft_delete(self, recipe: Recipe) -> None:
        recipe.deleted_at = datetime.now(UTC)
