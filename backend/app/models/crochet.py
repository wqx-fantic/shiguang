from __future__ import annotations

from sqlalchemy import ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import SearchableMixin, TimestampMixin, UUIDPkMixin


class CrochetProject(Base, UUIDPkMixin, TimestampMixin, SearchableMixin):
    __tablename__ = "crochet_projects"
    __table_args__ = (
        Index(
            "idx_crochet_user_status",
            "user_id",
            "status",
            "updated_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="in_progress", server_default=text("'in_progress'")
    )
    yarn_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    color: Mapped[str | None] = mapped_column(String(40), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    cover_image_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # 来源溯源：小红书收藏转换时记录 {platform, note_id, note_url, author, collected_at}
    source: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    images = relationship(
        "CrochetProjectImage",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="CrochetProjectImage.sort_order",
    )


class CrochetProjectImage(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "crochet_project_images"
    __table_args__ = (
        Index("idx_crochet_image_project_order", "project_id", "sort_order"),
    )

    project_id = mapped_column(ForeignKey("crochet_projects.id"), nullable=False)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)

    project = relationship("CrochetProject", back_populates="images")
