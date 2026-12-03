import uuid
from decimal import Decimal
from sqlalchemy import ForeignKey, ForeignKeyConstraint, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin


class OrderItem(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "order_items"
    __table_args__ = (
        UniqueConstraint("store_id", "order_id", "salla_item_id", name="uq_order_items_store_order_salla_item"),
        ForeignKeyConstraint(["store_id", "order_id"], ["orders.store_id", "orders.id"], ondelete="CASCADE", name="fk_order_items_store_order"),
        ForeignKeyConstraint(["store_id", "product_variant_id"], ["product_variants.store_id", "product_variants.id"], ondelete="RESTRICT", name="fk_order_items_store_variant"),
    )
    order_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    store_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True)
    product_variant_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    salla_item_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    product_name: Mapped[str] = mapped_column(String(500), nullable=False)
    sku: Mapped[str | None] = mapped_column(String(150), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    total_price: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    order = relationship("Order", back_populates="items")
