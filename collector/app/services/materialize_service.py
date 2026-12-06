from __future__ import annotations

import asyncio

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.logging import get_logger
from app.models import Author, Note, NoteImage, NoteSnapshot
from app.services.storage import StorageService
from app.sources.base import SourceNote, XHSDataSource

logger = get_logger("services.materialize")

# 图片并发下载上限：避免同时打满带宽/连接数
IMAGE_CONCURRENCY = 4


class MaterializeService:
    """收藏转存：按 note_id 拉详情 → 下载选中图片到对象存储 → 落库（不依赖任务）。"""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        source: XHSDataSource,
        storage: StorageService,
        download_images: bool,
    ) -> None:
        self.session_factory = session_factory
        self.source = source
        self.storage = storage
        self.download_images = download_images

    async def fetch(
        self, note_id: str, image_indices: list[int] | None = None
    ) -> dict:
        detail = await self.source.get_note_detail(note_id)
        return await self.fetch_from_note(note_id, image_indices, detail)

    async def fetch_from_note(
        self, note_id: str, image_indices: list[int] | None, detail: SourceNote
    ) -> dict:
        """以已拉取的详情落库（调用方可能复用了预览缓存，避免重复请求来源接口）。"""

        # 选择图片：传了 image_indices 则只收藏选中的；否则一键收藏全部
        if image_indices:
            selected = [
                (i, detail.images[i]) for i in image_indices if 0 <= i < len(detail.images)
            ]
        else:
            selected = list(enumerate(detail.images))

        # 并发下载图片（纯网络 I/O），DB 写入保持顺序以避免会话并发问题
        if self.download_images and self.storage.settings.enabled:
            downloaded = await self._download_concurrently(note_id, selected)
        else:
            downloaded = {index: (None, None) for index, _ in selected}

        async with self.session_factory() as session:
            await self._persist(session, detail)
            images = []
            for index, url in selected:
                object_key, object_url = downloaded.get(index, (None, None))
                images.append(
                    await self._persist_image(
                        session, note_id, index, url, object_key, object_url
                    )
                )
            await session.commit()

        return {
            "note": detail.model_dump(mode="json"),
            "images": images,
        }

    async def _download_concurrently(
        self, note_id: str, selected: list[tuple[int, str]]
    ) -> dict[int, tuple[str | None, str | None]]:
        """并发下载 + 上传图片；单张失败只记日志，不影响其余图片与收藏落库。"""
        semaphore = asyncio.Semaphore(IMAGE_CONCURRENCY)

        async def download_one(index: int, source_url: str) -> tuple[int, tuple[str | None, str | None]]:
            async with semaphore:
                try:
                    data = await self.source.download_image(source_url)
                    object_key, object_url = await self.storage.upload(
                        "favorite", note_id, index, source_url, data
                    )
                    return index, (object_key, object_url)
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "materialize image %s[%d] failed: %s", note_id, index, exc
                    )
                    return index, (None, None)

        results = await asyncio.gather(
            *(download_one(index, url) for index, url in selected),
            return_exceptions=True,
        )
        downloaded: dict[int, tuple[str | None, str | None]] = {}
        for res in results:
            if isinstance(res, tuple):
                downloaded[res[0]] = res[1]
        return downloaded

    async def _persist(self, session: AsyncSession, detail: SourceNote) -> None:
        if detail.author_id:
            await session.execute(
                pg_insert(Author)
                .values(
                    author_id=detail.author_id,
                    nickname=detail.author_nickname,
                    avatar=detail.author_avatar,
                    follower_count=detail.follower_count,
                )
                .on_conflict_do_update(
                    index_elements=[Author.author_id],
                    set_={
                        "nickname": detail.author_nickname,
                        "avatar": detail.author_avatar,
                        "follower_count": detail.follower_count,
                    },
                )
            )
        await session.execute(
            pg_insert(Note)
            .values(
                note_id=detail.note_id,
                task_id=None,  # 收藏转存不关联采集任务
                title=detail.title,
                desc=detail.desc,
                author_id=detail.author_id,
                author_nickname=detail.author_nickname,
                publish_time=detail.publish_time,
                like_count=detail.like_count,
                collect_count=detail.collect_count,
                comment_count=detail.comment_count,
                note_url=detail.note_url,
                raw_json=detail.raw or {},
            )
            .on_conflict_do_update(
                index_elements=[Note.note_id],
                set_={
                    "title": detail.title,
                    "desc": detail.desc,
                    "author_id": detail.author_id,
                    "author_nickname": detail.author_nickname,
                    "publish_time": detail.publish_time,
                    "like_count": detail.like_count,
                    "collect_count": detail.collect_count,
                    "comment_count": detail.comment_count,
                    "note_url": detail.note_url,
                    "raw_json": detail.raw or {},
                },
            )
        )
        session.add(
            NoteSnapshot(
                note_id=detail.note_id,
                like_count=detail.like_count,
                collect_count=detail.collect_count,
                comment_count=detail.comment_count,
            )
        )

    async def _persist_image(
        self,
        session: AsyncSession,
        note_id: str,
        index: int,
        source_url: str,
        object_key: str | None = None,
        object_url: str | None = None,
    ) -> dict:
        await session.execute(
            pg_insert(NoteImage)
            .values(
                note_id=note_id,
                index=index,
                source_url=source_url,
                object_key=object_key,
                object_url=object_url,
            )
            .on_conflict_do_update(
                index_elements=[NoteImage.note_id, NoteImage.index],
                set_={
                    "source_url": source_url,
                    "object_key": object_key,
                    "object_url": object_url,
                },
            )
        )
        return {
            "index": index,
            "source_url": source_url,
            "object_key": object_key,
            "object_url": object_url,
        }
