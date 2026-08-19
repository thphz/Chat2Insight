from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Message(Base):
    """Tin nhắn trong hội thoại."""

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), index=True)
    platform_message_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)

    sender_type: Mapped[str] = mapped_column(String(16), index=True)  # customer / agent / system
    sender_id: Mapped[str] = mapped_column(String(64))
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    message_type: Mapped[str] = mapped_column(String(32), default="text")  # text / attachment / link / system
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    raw_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")  # noqa: F821
    analysis: Mapped["MessageAnalysis | None"] = relationship(  # noqa: F821
        back_populates="message", uselist=False, cascade="all, delete-orphan"
    )