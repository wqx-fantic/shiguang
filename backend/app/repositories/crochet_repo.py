from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import CrochetProject, CrochetProjectImage


class CrochetRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_projects(
        self,
        user_id: uuid.UUID,
        status: str | None = None,
        cursor: uuid.UUID | None = None,
        limit: int = 20,
    ) -> tuple[list[CrochetProject], uuid.UUID | None]:
        stmt = select(CrochetProject).where(
            CrochetProject.user_id == user_id,
            CrochetProject.deleted_at.is_(None),
        )
        if status:
            stmt = stmt.where(CrochetProject.status == status)
        if cursor:
            stmt = stmt.where(CrochetProject.id < cursor)
        stmt = stmt.order_by(CrochetProject.id.desc()).limit(limit + 1)
        rows = list((await self.session.scalars(stmt)).all())
        next_cursor = rows[limit].id if len(rows) > limit else None
        return rows[:limit], next_cursor

    async def get_detail(self, user_id: uuid.UUID, project_id: uuid.UUID) -> CrochetProject | None:
        stmt = (
            select(CrochetProject)
            .options(selectinload(CrochetProject.images))
            .where(
                CrochetProject.id == project_id,
                CrochetProject.user_id == user_id,
                CrochetProject.deleted_at.is_(None),
            )
        )
        return (await self.session.scalars(stmt)).first()

    async def create(
        self,
        user_id: uuid.UUID,
        name: str,
        description: str,
        status: str,
        yarn_name: str | None,
        color: str | None,
        note: str | None,
        tags: list[str],
    ) -> CrochetProject:
        project = CrochetProject(
            user_id=user_id,
            name=name,
            description=description,
            status=status,
            yarn_name=yarn_name,
            color=color,
            note=note,
            tags=tags,
        )
        self.session.add(project)
        await self.session.flush()
        return project

    async def soft_delete(self, project: CrochetProject) -> None:
        project.deleted_at = datetime.now(UTC)

    async def add_image(
        self,
        project: CrochetProject,
        object_key: str,
        sort_order: int,
        width: int | None,
        height: int | None,
    ) -> CrochetProjectImage:
        image = CrochetProjectImage(
            project_id=project.id,
            object_key=object_key,
            sort_order=sort_order,
            width=width,
            height=height,
        )
        self.session.add(image)
        await self.session.flush()
        if project.cover_image_key is None:
            project.cover_image_key = object_key
        return image

    async def delete_image(
        self, project: CrochetProject, image_id: uuid.UUID
    ) -> bool:
        """删除作品图片并重新编号；封面被删时回退到首图。"""
        image = next((img for img in project.images if img.id == image_id), None)
        if image is None:
            return False
        await self.session.delete(image)
        remaining = [img for img in project.images if img.id != image_id]
        for i, img in enumerate(remaining):
            img.sort_order = i
        if project.cover_image_key == image.object_key:
            project.cover_image_key = remaining[0].object_key if remaining else None
        return True
