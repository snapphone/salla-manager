import uuid
from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin


class SyncJob(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "sync_jobs"
    __table_args__ = (
        UniqueConstraint("store_id", "id", name="uq_sync_jobs_store_id_id"),
        UniqueConstraint("dedupe_key", name="uq_sync_jobs_dedupe_key"),
    )
    store_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True)
    job_type: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued", server_default="queued", index=True)
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5, server_default="5")
    records_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    dedupe_key: Mapped[str | None] = mapped_column(String(180), nullable=True)
    cursor: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=func.jsonb_build_object())
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class SyncLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "sync_logs"
    __table_args__ = (
        ForeignKeyConstraint(["store_id", "job_id"], ["sync_jobs.store_id", "sync_jobs.id"], ondelete="CASCADE", name="fk_sync_logs_store_job"),
    )
    store_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    level: Mapped[str] = mapped_column(String(20), nullable=False, default="info", server_default="info")
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=func.jsonb_build_object())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
