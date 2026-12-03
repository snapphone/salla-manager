import uuid
from sqlalchemy import ForeignKey, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class StoreConnection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "store_connections"

    __table_args__ = (
        UniqueConstraint(
            "store_id",
            "provider",
            name="uq_store_connections_store_provider",
        ),
    )

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="salla",
    )

    external_account_id: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
    )

    granted_scopes: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )

    credentials = relationship(
        "OAuthCredential",
        back_populates="connection",
        uselist=False,
        cascade="all, delete-orphan",
    )
