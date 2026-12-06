from __future__ import annotations

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPkMixin


class SyncImportLog(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "sync_import_logs"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "client_id", "external_id", name="uq_sync_import_user_client_item"
        ),
    )

    user_id = mapped_column(ForeignKey("users.id"), nullable=False)
    client_id: Mapped[str] = mapped_column(String(128), nullable=False)
    entity: Mapped[str] = mapped_column(String(32), nullable=False)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
