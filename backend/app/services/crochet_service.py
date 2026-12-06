from __future__ import annotations

import uuid
from pathlib import Path

import boto3
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.repositories import CrochetRepository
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


class CrochetService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    async def list(
        self,
        user_id: uuid.UUID,
        status: str | None,
        cursor: uuid.UUID | None,
        limit: int,
    ) -> CrochetProjectListResponse:
        rows, next_cursor = await CrochetRepository(self.session).list_projects(
            user_id, status, cursor, limit
        )
        return CrochetProjectListResponse(
            items=[self._project_read(row) for row in rows],
            next_cursor=next_cursor,
        )

    async def detail(self, user_id: uuid.UUID, project_id: uuid.UUID) -> CrochetProjectDetail:
        project = await CrochetRepository(self.session).get_detail(user_id, project_id)
        if project is None:
            raise AppError("CROCHET_PROJECT_NOT_FOUND", "钩织作品不存在", status=404)
        return CrochetProjectDetail(
            **self._project_read(project).model_dump(),
            images=[self._image_read(image) for image in project.images],
        )

    async def create(self, user_id: uuid.UUID, body: CrochetProjectCreate) -> CrochetProjectRead:
        project = await CrochetRepository(self.session).create(
            user_id,
            body.name.strip(),
            body.description.strip(),
            body.status,
            body.yarn_name,
            body.color,
            body.note,
            body.tags,
        )
        return self._project_read(project)

    async def update(
        self, user_id: uuid.UUID, project_id: uuid.UUID, body: CrochetProjectUpdate
    ) -> CrochetProjectRead:
        project = await CrochetRepository(self.session).get_detail(user_id, project_id)
        if project is None:
            raise AppError("CROCHET_PROJECT_NOT_FOUND", "钩织作品不存在", status=404)
        changes = body.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(project, field, value)
        return self._project_read(project)

    async def remove(self, user_id: uuid.UUID, project_id: uuid.UUID) -> None:
        project = await CrochetRepository(self.session).get_detail(user_id, project_id)
        if project is None:
            raise AppError("CROCHET_PROJECT_NOT_FOUND", "钩织作品不存在", status=404)
        await CrochetRepository(self.session).soft_delete(project)

    async def remove_image(
        self, user_id: uuid.UUID, project_id: uuid.UUID, image_id: uuid.UUID
    ) -> None:
        project = await CrochetRepository(self.session).get_detail(user_id, project_id)
        if project is None:
            raise AppError("CROCHET_PROJECT_NOT_FOUND", "钩织作品不存在", status=404)
        removed = await CrochetRepository(self.session).delete_image(project, image_id)
        if not removed:
            raise AppError("CROCHET_IMAGE_NOT_FOUND", "图片不存在", status=404)

    async def upload_url(
        self,
        user_id: uuid.UUID,
        project_id: uuid.UUID,
        body: CrochetUploadUrlRequest,
    ) -> CrochetUploadUrlResponse:
        project = await CrochetRepository(self.session).get_detail(user_id, project_id)
        if project is None:
            raise AppError("CROCHET_PROJECT_NOT_FOUND", "钩织作品不存在", status=404)
        storage = self.settings.storage
        if not storage.enabled:
            raise AppError("STORAGE_NOT_CONFIGURED", "对象存储未配置", status=503)

        ext = Path(body.filename).suffix.lower() if body.filename else ""
        if not ext:
            ext = {
                "image/jpeg": ".jpg",
                "image/png": ".png",
                "image/webp": ".webp",
                "image/gif": ".gif",
            }.get(body.content_type, ".bin")
        object_key = f"crochet/{project.id}/{uuid.uuid4()}{ext}"
        client = boto3.client(
            "s3",
            endpoint_url=storage.endpoint_url,
            aws_access_key_id=storage.access_key,
            aws_secret_access_key=storage.secret_key,
            region_name=storage.region or "us-east-1",
        )
        upload_url = client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": storage.bucket,
                "Key": object_key,
                "ContentType": body.content_type,
                "CacheControl": "public, max-age=31536000, immutable",
            },
            ExpiresIn=3600,
        )
        return CrochetUploadUrlResponse(
            upload_url=upload_url,
            object_key=object_key,
            public_url=self._public_url(object_key),
        )

    async def confirm_image(
        self,
        user_id: uuid.UUID,
        project_id: uuid.UUID,
        body: CrochetImageConfirmRequest,
    ) -> CrochetImageRead:
        project = await CrochetRepository(self.session).get_detail(user_id, project_id)
        if project is None:
            raise AppError("CROCHET_PROJECT_NOT_FOUND", "钩织作品不存在", status=404)
        prefix = f"crochet/{project.id}/"
        if not body.object_key.startswith(prefix):
            raise AppError("INVALID_OBJECT_KEY", "图片对象键不属于该作品", status=400)
        image = await CrochetRepository(self.session).add_image(
            project, body.object_key, body.sort_order, body.width, body.height
        )
        return self._image_read(image)

    def _project_read(self, project) -> CrochetProjectRead:
        return CrochetProjectRead(
            id=project.id,
            name=project.name,
            description=project.description,
            status=project.status,
            yarn_name=project.yarn_name,
            color=project.color,
            note=project.note,
            tags=project.tags,
            cover_image_key=project.cover_image_key,
            cover_url=self._public_url(project.cover_image_key)
            if project.cover_image_key
            else None,
            source=project.source,
            updated_at=project.updated_at,
        )

    def _image_read(self, image) -> CrochetImageRead:
        return CrochetImageRead(
            id=image.id,
            object_key=image.object_key,
            sort_order=image.sort_order,
            width=image.width,
            height=image.height,
            url=self._public_url(image.object_key),
        )

    def _public_url(self, object_key: str) -> str:
        storage = self.settings.storage
        if storage.public_base_url:
            return f"{storage.public_base_url.rstrip('/')}/{object_key}"
        if storage.endpoint_url:
            return f"{storage.endpoint_url.rstrip('/')}/{storage.bucket}/{object_key}"
        return object_key
