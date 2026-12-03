import uuid
from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, ForeignKeyConstraint, Integer, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin


class Inventory(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "inventory"
    __table_args__ = (
        UniqueConstraint("store_id", "variant_id", name="uq_inventory_store_variant"),
        ForeignKeyConstraint(["store_id", "variant_id"], ["product_variants.store_id", "product_variants.id"], ondelete="CASCADE", name="fk_inventory_store_variant"),
    )
    store_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True)
    variant_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    is_unlimited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    reserved_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    variant = relationship("ProductVariant", back_populates="inventory")
