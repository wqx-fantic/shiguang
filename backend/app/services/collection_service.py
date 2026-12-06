from __future__ import annotations

import uuid
from pathlib import Path

import boto3
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.repositories.collection_repo import CollectionRepository
from app.schemas.collection import (
    CollectionCreate,
    CollectionImageConfirmRequest,
    CollectionListResponse,
    CollectionRead,
    CollectionUpdate,
    CollectionUploadUrlRequest,
    CollectionUploadUrlResponse,
)


def default_status_for_kind(kind: str, status: str | None) -> str | None:
    if status:
        return status
    if kind == "crochet":
        return "in_progress"
    return "saved"


class CollectionService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.session = session
        self.redis = redis
        self.settings = settings

    async def list(
        self,
        user_id: uuid.UUID,
        *,
        kind: str | None = None,
        status: str | None = None,
        tag: str | None = None,
        cursor: uuid.UUID | None = None,
        limit: int = 50,
    ) -> CollectionListResponse:
        rows, next_cursor = await CollectionRepository(self.session).list_items(
            user_id,
            kind=kind,
            status=status,
            tag=tag,
            cursor=cursor,
            limit=limit,
        )
        return CollectionListResponse(
            items=[self._read(row) for row in rows],
            next_cursor=next_cursor,
        )

    async def detail(self, user_id: uuid.UUID, item_id: uuid.UUID) -> CollectionRead:
        item = await CollectionRepository(self.session).get(user_id, item_id)
        if item is None:
            raise AppError("COLLECTION_NOT_FOUND", "收藏不存在", status=404)
        return self._read(item)

    async def create(self, user_id: uuid.UUID, body: CollectionCreate) -> CollectionRead:
        name = body.name.strip()
        if not name:
            raise AppError("INVALID_COLLECTION_NAME", "名称不能为空", status=400)
        item = await CollectionRepository(self.session).create(
            user_id,
            name=name,
            description=body.description.strip(),
            kind=body.kind,
            status=default_status_for_kind(body.kind, body.status),
            tags=list(body.tags or []),
            payload=dict(body.payload or {}),
            source={"platform": "manual"},
        )
        await self.session.commit()
        await self.session.refresh(item)
        return self._read(item)

    async def update(
        self, user_id: uuid.UUID, item_id: uuid.UUID, body: CollectionUpdate
    ) -> CollectionRead:
        item = await CollectionRepository(self.session).get(user_id, item_id)
        if item is None:
            raise AppError("COLLECTION_NOT_FOUND", "收藏不存在", status=404)
        changes = body.model_dump(exclude_unset=True)
        for field, value in changes.items():
            if field in ("name", "description") and isinstance(value, str):
                value = value.strip()
            setattr(item, field, value)
        await self.session.commit()
        await self.session.refresh(item)
        return self._read(item)

    async def remove(self, user_id: uuid.UUID, item_id: uuid.UUID) -> None:
        item = await CollectionRepository(self.session).get(user_id, item_id)
        if item is None:
            raise AppError("COLLECTION_NOT_FOUND", "收藏不存在", status=404)
        await CollectionRepository(self.session).soft_delete(item)
        await self.session.commit()

    async def remove_image(
        self, user_id: uuid.UUID, item_id: uuid.UUID, image_index: int
    ) -> None:
        item = await CollectionRepository(self.session).get(user_id, item_id)
        if item is None:
            raise AppError("COLLECTION_NOT_FOUND", "收藏不存在", status=404)
        images = list(item.images or [])
        target = next((img for img in images if int(img.get("index", -1)) == image_index), None)
        if target is None and 0 <= image_index < len(images):
            target = images[image_index]
        if target is None:
            raise AppError("COLLECTION_IMAGE_NOT_FOUND", "图片不存在", status=404)
        remaining = [img for img in images if img is not target]
        for i, img in enumerate(remaining):
            img["index"] = i
        item.images = remaining
        removed_key = target.get("object_key")
        removed_url = target.get("url")
        if item.cover_key and item.cover_key == removed_key:
            item.cover_key = remaining[0].get("object_key") if remaining else None
            item.cover_url = (
                remaining[0].get("url") or self._public_url(item.cover_key)
                if remaining and item.cover_key
                else (remaining[0].get("url") if remaining else None)
            )
        elif item.cover_url and item.cover_url == removed_url:
            item.cover_url = remaining[0].get("url") if remaining else None
            item.cover_key = remaining[0].get("object_key") if remaining else None
        await self.session.commit()

    async def upload_url(
        self,
        user_id: uuid.UUID,
        item_id: uuid.UUID,
        body: CollectionUploadUrlRequest,
    ) -> CollectionUploadUrlResponse:
        item = await CollectionRepository(self.session).get(user_id, item_id)
        if item is None:
            raise AppError("COLLECTION_NOT_FOUND", "收藏不存在", status=404)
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
        object_key = f"collections/{item.id}/{uuid.uuid4()}{ext}"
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
        return CollectionUploadUrlResponse(
            upload_url=upload_url,
            object_key=object_key,
            public_url=self._public_url(object_key),
        )

    async def confirm_image(
        self,
        user_id: uuid.UUID,
        item_id: uuid.UUID,
        body: CollectionImageConfirmRequest,
    ) -> CollectionRead:
        item = await CollectionRepository(self.session).get(user_id, item_id)
        if item is None:
            raise AppError("COLLECTION_NOT_FOUND", "收藏不存在", status=404)
        prefix = f"collections/{item.id}/"
        # 兼容迁移前来自 crochet/{id}/ 的 key
        if not (
            body.object_key.startswith(prefix)
            or body.object_key.startswith(f"crochet/")
        ):
            raise AppError("INVALID_OBJECT_KEY", "图片对象键不属于该收藏", status=400)
        images = list(item.images or [])
        public_url = self._public_url(body.object_key)
        images.append(
            {
                "index": body.sort_order if body.sort_order else len(images),
                "object_key": body.object_key,
                "url": public_url,
                "width": body.width,
                "height": body.height,
            }
        )
        for i, img in enumerate(images):
            img["index"] = i
        item.images = images
        if not item.cover_key and not item.cover_url:
            item.cover_key = body.object_key
            item.cover_url = public_url
        await self.session.commit()
        await self.session.refresh(item)
        return self._read(item)

    def _read(self, item) -> CollectionRead:
        cover_url = item.cover_url
        if not cover_url and item.cover_key:
            cover_url = self._public_url(item.cover_key)
        return CollectionRead(
            id=item.id,
            name=item.name,
            description=item.description,
            kind=item.kind,
            status=item.status,
            tags=list(item.tags or []),
            cover_key=item.cover_key,
            cover_url=cover_url,
            images=list(item.images or []),
            payload=dict(item.payload or {}),
            source=dict(item.source or {}),
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    def _public_url(self, object_key: str | None) -> str | None:
        if not object_key:
            return None
        storage = self.settings.storage
        if storage.public_base_url:
            return f"{storage.public_base_url.rstrip('/')}/{object_key}"
        if storage.endpoint_url:
            return f"{storage.endpoint_url.rstrip('/')}/{storage.bucket}/{object_key}"
        return object_key
