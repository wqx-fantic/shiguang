from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.collection import (
    CollectionCreate,
    CollectionImageConfirmRequest,
    CollectionListResponse,
    CollectionRead,
    CollectionUpdate,
    CollectionUploadUrlRequest,
    CollectionUploadUrlResponse,
)
from app.services.collection_service import CollectionService

router = APIRouter(prefix="/collections", tags=["collections"])


@router.get("", response_model=CollectionListResponse)
async def list_collections(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
    kind: str | None = Query(default=None),
    status: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    cursor: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
) -> CollectionListResponse:
    return await CollectionService(session, redis, settings).list(
        user.id,
        kind=kind,
        status=status,
        tag=tag,
        cursor=cursor,
        limit=limit,
    )


@router.post("", response_model=CollectionRead, status_code=status.HTTP_201_CREATED)
async def create_collection(
    body: CollectionCreate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> CollectionRead:
    return await CollectionService(session, redis, settings).create(user.id, body)


@router.get("/{item_id}", response_model=CollectionRead)
async def get_collection(
    item_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> CollectionRead:
    return await CollectionService(session, redis, settings).detail(user.id, item_id)


@router.patch("/{item_id}", response_model=CollectionRead)
async def update_collection(
    item_id: uuid.UUID,
    body: CollectionUpdate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> CollectionRead:
    return await CollectionService(session, redis, settings).update(user.id, item_id, body)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_collection(
    item_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await CollectionService(session, redis, settings).remove(user.id, item_id)


@router.post(
    "/{item_id}/images/upload-url",
    response_model=CollectionUploadUrlResponse,
)
async def image_upload_url(
    item_id: uuid.UUID,
    body: CollectionUploadUrlRequest,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> CollectionUploadUrlResponse:
    return await CollectionService(session, redis, settings).upload_url(user.id, item_id, body)


@router.post("/{item_id}/images/confirm", response_model=CollectionRead)
async def confirm_image(
    item_id: uuid.UUID,
    body: CollectionImageConfirmRequest,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> CollectionRead:
    return await CollectionService(session, redis, settings).confirm_image(user.id, item_id, body)


@router.delete(
    "/{item_id}/images/{image_index}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_image(
    item_id: uuid.UUID,
    image_index: int,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await CollectionService(session, redis, settings).remove_image(
        user.id, item_id, image_index
    )
