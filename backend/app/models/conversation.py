from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Conversation(Base):
    """Một phiên hội thoại Messenger giữa khách và page."""

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    platform_conversation_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    message_count: Mapped[int] = mapped_column(Integer, default=0)
    customer_message_count: Mapped[int] = mapped_column(Integer, default=0)
    agent_message_count: Mapped[int] = mapped_column(Integer, default=0)

    status: Mapped[str] = mapped_column(String(32), default="OPEN")  # OPEN / CLOSED
    conversion_status: Mapped[str] = mapped_column(
        String(32), default="NO_ACTION"
    )  # NO_ACTION / WON / LOST / IN_PROGRESS

    lead_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    purchase_probability: Mapped[float | None] = mapped_column(Float, nullable=True)

    customer: Mapped["Customer"] = relationship(back_populates="conversations")  # noqa: F821
    messages: Mapped[list["Message"]] = relationship(  # noqa: F821
        back_populates="conversation", cascade="all, delete-orphan"
    )
    analysis: Mapped["ConversationAnalysis | None"] = relationship(  # noqa: F821
        back_populates="conversation", uselist=False, cascade="all, delete-orphan"
    )