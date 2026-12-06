from __future__ import annotations

import asyncio
import mimetypes
from pathlib import PurePosixPath

import boto3

from app.core.config import StorageSettings
from app.core.logging import get_logger

logger = get_logger("services.storage")


class StorageService:
    """图片转存到对象存储（MinIO / S3），避免外链过期与防盗链。"""

    def __init__(self, settings: StorageSettings) -> None:
        self.settings = settings
        self._client = None

    def _ensure_client(self):
        if self._client is None:
            self._client = boto3.client(
                "s3",
                endpoint_url=self.settings.endpoint_url,
                aws_access_key_id=self.settings.access_key,
                aws_secret_access_key=self.settings.secret_key.get_secret_value(),
                region_name=self.settings.region,
            )
        return self._client

    def _object_key(self, task_id: str, note_id: str, index: int, source_url: str) -> str:
        ext = PurePosixPath(source_url.split("?", 1)[0]).suffix.lower()
        if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
            ext = ".img"
        return f"{self.settings.key_prefix}/{task_id}/{note_id}/{index}{ext}"

    def _upload_sync(
        self, object_key: str, data: bytes, source_url: str
    ) -> str:
        client = self._ensure_client()
        content_type = mimetypes.guess_type(source_url)[0] or "application/octet-stream"
        client.put_object(
            Bucket=self.settings.bucket,
            Key=object_key,
            Body=data,
            ContentType=content_type,
        )
        base = self.settings.public_base_url.rstrip("/")
        return f"{base}/{object_key}"

    async def upload(
        self, task_id: str, note_id: str, index: int, source_url: str, data: bytes
    ) -> tuple[str, str]:
        """返回 (object_key, public_url)。"""
        object_key = self._object_key(task_id, note_id, index, source_url)
        public_url = await asyncio.to_thread(
            self._upload_sync, object_key, data, source_url
        )
        return object_key, public_url
