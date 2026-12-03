from sqlalchemy import Boolean, CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Store(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "stores"
    __table_args__ = (
        CheckConstraint(
            "length(currency_code) = 3",
            name="currency_code_length",
        ),
        CheckConstraint(
            "currency_code = upper(currency_code)",
            name="currency_code_uppercase",
        ),
    )

    salla_store_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        unique=True,
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    domain: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    currency_code: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="SAR",
        server_default="SAR",
        comment="ISO 4217 currency code configured independently for each store",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    user_access = relationship(
        "UserStoreAccess",
        back_populates="store",
        cascade="all, delete-orphan",
    )

    settings = relationship(
        "StoreSetting",
        back_populates="store",
        cascade="all, delete-orphan",
    )
