from __future__ import annotations

import uuid

from fastapi import APIRouter, status

from app.api.deps import DbSessionDep, UserDep
from app.core.errors import AppError
from app.repositories.recipe_repo import RecipeRepository
from app.schemas.recipe import RecipeCreate, RecipeRead, RecipeUpdate

router = APIRouter(prefix="/recipes", tags=["recipes"])


@router.get("", response_model=list[RecipeRead])
async def list_recipes(user: UserDep, session: DbSessionDep) -> list[RecipeRead]:
    recipes = await RecipeRepository(session).list_recipes(user.id)
    return [RecipeRead.model_validate(r) for r in recipes]


@router.post("", response_model=RecipeRead, status_code=status.HTTP_201_CREATED)
async def create_recipe(
    body: RecipeCreate, user: UserDep, session: DbSessionDep
) -> RecipeRead:
    name = body.name.strip()
    if not name:
        raise AppError("INVALID_RECIPE_NAME", "菜谱名称不能为空", status=400)
    recipe = await RecipeRepository(session).create(
        user.id,
        name=name,
        description=body.description.strip(),
    )
    await session.commit()
    await session.refresh(recipe)
    return RecipeRead.model_validate(recipe)


@router.get("/{recipe_id}", response_model=RecipeRead)
async def get_recipe(
    recipe_id: uuid.UUID, user: UserDep, session: DbSessionDep
) -> RecipeRead:
    recipe = await RecipeRepository(session).get(user.id, recipe_id)
    if recipe is None:
        raise AppError("RECIPE_NOT_FOUND", "菜谱不存在", status=404)
    return RecipeRead.model_validate(recipe)


@router.patch("/{recipe_id}", response_model=RecipeRead)
async def update_recipe(
    recipe_id: uuid.UUID,
    body: RecipeUpdate,
    user: UserDep,
    session: DbSessionDep,
) -> RecipeRead:
    repo = RecipeRepository(session)
    recipe = await repo.get(user.id, recipe_id)
    if recipe is None:
        raise AppError("RECIPE_NOT_FOUND", "菜谱不存在", status=404)
    updated = await repo.update(
        recipe,
        name=body.name,
        description=body.description,
        payload=body.payload,
    )
    await session.commit()
    await session.refresh(updated)
    return RecipeRead.model_validate(updated)


@router.delete("/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_recipe(
    recipe_id: uuid.UUID, user: UserDep, session: DbSessionDep
) -> None:
    repo = RecipeRepository(session)
    recipe = await repo.get(user.id, recipe_id)
    if recipe is None:
        raise AppError("RECIPE_NOT_FOUND", "菜谱不存在", status=404)
    await repo.soft_delete(recipe)
    await session.commit()


@router.delete(
    "/{recipe_id}/images/{image_index}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_recipe_image(
    recipe_id: uuid.UUID,
    image_index: int,
    user: UserDep,
    session: DbSessionDep,
) -> None:
    repo = RecipeRepository(session)
    recipe = await repo.get(user.id, recipe_id)
    if recipe is None:
        raise AppError("RECIPE_NOT_FOUND", "菜谱不存在", status=404)
    removed = await repo.remove_image(recipe, image_index)
    if not removed:
        raise AppError("RECIPE_IMAGE_NOT_FOUND", "图片不存在", status=404)
    await session.commit()
