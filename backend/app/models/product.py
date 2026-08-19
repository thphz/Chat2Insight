from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Product(Base):
    """Sản phẩm (gà giống / combo) của fanpage."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)  # e.g. ga-ai-cap, ga-tha-vuon
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)  # e.g. "con", "combo"
    price: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class SalesEvent(Base):
    """Sự kiện bán hàng (đơn hàng, follow-up...)."""

    __tablename__ = "sales_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int | None] = mapped_column(
        ForeignKey("conversations.id"), nullable=True, index=True
    )
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)

    event_type: Mapped[str] = mapped_column(String(32), default="ORDER")  # ORDER / FOLLOW_UP / REORDER
    amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)