import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class OAuthCredential(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "oauth_credentials"

    connection_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("store_connections.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    encrypted_access_token: Mapped[bytes] = mapped_column(
        LargeBinary,
        nullable=False,
    )

    encrypted_refresh_token: Mapped[bytes | None] = mapped_column(
        LargeBinary,
        nullable=True,
    )

    access_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    encryption_key_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )

    connection = relationship(
        "StoreConnection",
        back_populates="credentials",
    )
