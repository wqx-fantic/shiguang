from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status

from app.api.deps import DbSessionDep, RedisDep, SettingsDep, UserDep
from app.schemas.crochet import (
    CrochetImageConfirmRequest,
    CrochetImageRead,
    CrochetProjectCreate,
    CrochetProjectDetail,
    CrochetProjectListResponse,
    CrochetProjectRead,
    CrochetProjectUpdate,
    CrochetUploadUrlRequest,
    CrochetUploadUrlResponse,
)
from app.services import CrochetService

router = APIRouter(prefix="/crochet", tags=["crochet"])


@router.get("/projects", response_model=CrochetProjectListResponse)
async def list_projects(
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
    status: str | None = Query(default=None),
    cursor: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> CrochetProjectListResponse:
    return await CrochetService(session, redis, settings).list(
        user.id,
        status,
        cursor,
        limit,
    )


@router.post("/projects", response_model=CrochetProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: CrochetProjectCreate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> CrochetProjectRead:
    return await CrochetService(session, redis, settings).create(user.id, body)


@router.get("/projects/{project_id}", response_model=CrochetProjectDetail)
async def project_detail(
    project_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> CrochetProjectDetail:
    return await CrochetService(session, redis, settings).detail(user.id, project_id)


@router.patch("/projects/{project_id}", response_model=CrochetProjectRead)
async def update_project(
    project_id: uuid.UUID,
    body: CrochetProjectUpdate,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> CrochetProjectRead:
    return await CrochetService(session, redis, settings).update(user.id, project_id, body)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await CrochetService(session, redis, settings).remove(user.id, project_id)


@router.post(
    "/projects/{project_id}/images/upload-url",
    response_model=CrochetUploadUrlResponse,
)
async def image_upload_url(
    project_id: uuid.UUID,
    body: CrochetUploadUrlRequest,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> CrochetUploadUrlResponse:
    return await CrochetService(session, redis, settings).upload_url(user.id, project_id, body)


@router.post(
    "/projects/{project_id}/images/confirm",
    response_model=CrochetImageRead,
)
async def confirm_image(
    project_id: uuid.UUID,
    body: CrochetImageConfirmRequest,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> CrochetImageRead:
    return await CrochetService(session, redis, settings).confirm_image(user.id, project_id, body)


@router.delete(
    "/projects/{project_id}/images/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_image(
    project_id: uuid.UUID,
    image_id: uuid.UUID,
    user: UserDep,
    session: DbSessionDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> None:
    await CrochetService(session, redis, settings).remove_image(
        user.id, project_id, image_id
    )
