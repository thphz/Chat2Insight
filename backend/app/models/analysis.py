from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class MessageAnalysis(Base):
    """Kết quả AI phân tích từng tin nhắn (intent, sentiment, entities)."""

    __tablename__ = "message_analysis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"), unique=True, index=True)

    intent: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sentiment: Mapped[str | None] = mapped_column(String(32), nullable=True)
    entities: Mapped[dict] = mapped_column(JSON, default=dict)

    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    model_used: Mapped[str | None] = mapped_column(String(64), nullable=True)

    message: Mapped["Message"] = relationship(back_populates="analysis")  # noqa: F821


class ConversationAnalysis(Base):
    """Kết quả AI phân tích cả hội thoại (objection, funnel stage, summary)."""

    __tablename__ = "conversation_analysis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), unique=True, index=True)

    objection: Mapped[str | None] = mapped_column(String(32), nullable=True)
    objection_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    funnel_stage: Mapped[str | None] = mapped_column(String(32), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    followup_needed: Mapped[bool] = mapped_column(Boolean, default=False)
    followup_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    model_used: Mapped[str | None] = mapped_column(String(64), nullable=True)

    conversation: Mapped["Conversation"] = relationship(back_populates="analysis")  # noqa: F821


class CustomerScore(Base):
    """Điểm lead score của khách hàng (historical snapshot)."""

    __tablename__ = "customer_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    score: Mapped[float] = mapped_column()
    score_type: Mapped[str] = mapped_column(String(32), default="lead")
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


class Recommendation(Base):
    """Đề xuất hành động follow-up / cải thiện bán hàng."""

    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int | None] = mapped_column(
        ForeignKey("conversations.id"), nullable=True, index=True
    )
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    recommendation_type: Mapped[str] = mapped_column(String(32), default="FOLLOW_UP")
    content: Mapped[str] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(16), default="low")  # high / medium / low
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)