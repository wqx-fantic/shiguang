from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.repositories.collection_repo import CollectionRepository
from app.services.collection_service import default_status_for_kind
from app.services.xhs_service import XhsService
from app.utils.text import clean_hashtags

logger = logging.getLogger(__name__)

VALID_KINDS = ("crochet", "recipe", "note")


class FavoriteService:
    """小红书收藏转换：拉取素材 → 写入统一收藏库（幂等）。"""

    def __init__(self, session: AsyncSession, xhs: XhsService) -> None:
        self.session = session
        self.xhs = xhs

    async def favorite(
        self,
        user_id: uuid.UUID,
        kind: str,
        note_id: str,
        image_indices: list[int] | None = None,
        tags: list[str] | None = None,
    ) -> dict:
        if kind not in VALID_KINDS:
            raise AppError(
                "INVALID_KIND",
                "kind 仅支持 recipe / crochet / note",
                status=400,
            )

        repo = CollectionRepository(self.session)
        existing = await repo.find_by_note_id(user_id, note_id)
        if existing is not None:
            cleaned = list(
                dict.fromkeys(t.strip()[:32] for t in (tags or []) if t and t.strip())
            )[:12]
            if cleaned and cleaned != list(existing.tags or []):
                existing.tags = cleaned
                existing.updated_at = datetime.now(UTC)
                await self.session.commit()
            return {"kind": existing.kind, "id": existing.id, "created": False}

        material = await self.xhs.fetch(note_id, image_indices)
        note = material["note"]
        images = material["images"]

        source_meta = {
            "platform": "xiaohongshu",
            "note_id": note.get("note_id") or note_id,
            "note_url": note.get("note_url"),
            "author": note.get("author_nickname"),
            "collected_at": datetime.now(UTC).isoformat(),
        }

        stored_images = [
            {
                "index": image["index"],
                "source_url": image.get("source_url"),
                "object_key": image.get("object_key"),
                "url": image.get("object_url"),
            }
            for image in images
            if image.get("object_url") or image.get("object_key")
        ]

        default_name = {
            "crochet": "小红书钩织灵感",
            "recipe": "小红书菜谱灵感",
            "note": "小红书收藏",
        }[kind]

        cover_key = next(
            (img.get("object_key") for img in stored_images if img.get("object_key")),
            None,
        )
        cover_url = next(
            (img.get("url") for img in stored_images if img.get("url")),
            None,
        )

        item = await repo.create(
            user_id,
            name=clean_hashtags(note.get("title") or default_name)[:200],
            description=clean_hashtags(note.get("desc") or ""),
            kind=kind,
            status=default_status_for_kind(kind, "draft" if kind == "crochet" else "saved"),
            tags=list(
                dict.fromkeys(t.strip()[:32] for t in (tags or []) if t and t.strip())
            )[:12],
            payload={},
            source=source_meta,
            images=stored_images,
            cover_key=cover_key,
            cover_url=cover_url,
        )
        await self.session.commit()
        logger.info("favorited collection kind=%s note=%s user=%s", kind, note_id, user_id)
        return {"kind": kind, "id": item.id, "created": True}
