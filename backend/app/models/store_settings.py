import uuid
from typing import Any

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class StoreSetting(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "store_settings"
    __table_args__ = (
        UniqueConstraint(
            "store_id",
            "key",
            name="uq_store_settings_store_id_key",
        ),
    )

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    key: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )

    value: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    store = relationship("Store", back_populates="settings")
