"""Pipeline analysis: chạy AI analysis cho messages + conversations, lưu vào DB.

Flow (plan.md §7): message → intent/entity/sentiment (message-level)
→ conversation → objection/funnel/summary (conversation-level) → lead score.

Tối ưu tốc độ: xử lý SONG SONG nhiều hội thoại (LLM free tier chậm ~15-25s/call,
chạy tuần tự 482 conv mất 7-10h). Mỗi worker dùng session riêng, commit theo
conversation → resume an toàn khi chạy lại.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.conversation_analysis import analyze_conversation
from app.ai.lead_score import score_lead
from app.ai.message_analysis import analyze_message
from app.core.database import SessionLocal
from app.models import (
    Conversation,
    ConversationAnalysis,
    Message,
    MessageAnalysis,
)
from app.models.constants import SENDER_CUSTOMER, SENDER_SYSTEM

logger = logging.getLogger(__name__)


def _is_analyzable(m: Message) -> bool:
    return (
        m.sender_type == SENDER_CUSTOMER
        and m.message_type == "text"
        and m.content is not None
        and bool(m.content.strip())
    )


def analyze_message_row(db: Session, msg: Message, model_used: str = "hybrid") -> MessageAnalysis | None:
    """Phân tích 1 tin nhắn (chỉ tin khách dạng text). Upsert MessageAnalysis."""
    if not _is_analyzable(msg):
        return None
    result = analyze_message(msg.content)
    analysis = db.execute(
        select(MessageAnalysis).where(MessageAnalysis.message_id == msg.id)
    ).scalar_one_or_none()
    if analysis is None:
        analysis = MessageAnalysis(message_id=msg.id)
        db.add(analysis)
    analysis.intent = result["intent"]
    analysis.sentiment = result["sentiment"]
    analysis.entities = result["entities"]
    analysis.model_used = f'{model_used}:{result.get("source", "rule")}'
    analysis.processed_at = datetime.now(timezone.utc)
    db.flush()
    return analysis


def analyze_conversation_row(
    db: Session, conv: Conversation, model_used: str = "hybrid"
) -> ConversationAnalysis | None:
    """Phân tích cả hội thoại + cập nhật lead score / purchase_probability / conversion_status."""
    msgs = db.execute(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.timestamp)
    ).scalars().all()

    customer_texts = [m.content or "" for m in msgs if m.sender_type == SENDER_CUSTOMER]
    result = analyze_conversation(customer_texts)

    analysis = db.execute(
        select(ConversationAnalysis).where(ConversationAnalysis.conversation_id == conv.id)
    ).scalar_one_or_none()
    if analysis is None:
        analysis = ConversationAnalysis(conversation_id=conv.id)
        db.add(analysis)
    analysis.objection = result["objection"]
    analysis.objection_detail = result["objection_detail"]
    analysis.funnel_stage = result["funnel_stage"]
    analysis.summary = result["summary"]
    analysis.followup_needed = result["followup_needed"]
    analysis.followup_reason = result["followup_reason"]
    analysis.model_used = f'{model_used}:{result.get("source", "rule")}'
    analysis.analyzed_at = datetime.now(timezone.utc)

    # --- Lead score ---
    intents = [
        a.intent
        for a in db.execute(
            select(MessageAnalysis).join(Message).where(
                Message.conversation_id == conv.id
            )
        ).scalars().all()
        if a.intent
    ]
    intent_counts: dict[str, int] = {}
    for i in intents:
        intent_counts[i] = intent_counts.get(i, 0) + 1

    entities = [
        a.entities
        for a in db.execute(
            select(MessageAnalysis).join(Message).where(
                Message.conversation_id == conv.id
            )
        ).scalars().all()
        if a.entities
    ]
    sentiment = None
    for a in db.execute(
        select(MessageAnalysis).join(Message).where(
            Message.conversation_id == conv.id
        )
    ).scalars().all():
        if a.sentiment and a.sentiment != "NEUTRAL":
            sentiment = a.sentiment

    duration_hours = 0.0
    if conv.started_at and conv.ended_at:
        duration_hours = max(0.0, (conv.ended_at - conv.started_at).total_seconds() / 3600)

    score, prob = score_lead(
        customer_message_count=conv.customer_message_count,
        agent_message_count=conv.agent_message_count,
        duration_hours=duration_hours,
        response_time_minutes=None,
        intent_counts=intent_counts,
        entities=entities,
        sentiment=sentiment,
        objection=result["objection"],
        funnel_stage=result["funnel_stage"],
    )
    conv.lead_score = score
    conv.purchase_probability = prob
    if result["funnel_stage"] == "CONVERSION":
        conv.conversion_status = "WON"
    elif result["objection"] and conv.conversion_status == "NO_ACTION":
        conv.conversion_status = "LOST"

    db.flush()
    return analysis


def _process_conversation(conv_id: int) -> tuple[int, int, bool]:
    """Xử lý 1 hội thoại trong session riêng (thread-safe). Trả (conv_id, msgs, ok)."""
    msgs_done = 0
    try:
        with SessionLocal() as db:
            conv = db.get(Conversation, conv_id)
            if conv is None:
                return (conv_id, 0, False)
            for msg in db.execute(
                select(Message).where(Message.conversation_id == conv.id)
            ).scalars().all():
                if _is_analyzable(msg):
                    a = analyze_message_row(db, msg)
                    if a is not None:
                        msgs_done += 1
            analyze_conversation_row(db, conv)
            db.commit()
            logger.info("Analyzed conversation %s (lead=%.1f, stage=%s)",
                        conv.platform_conversation_id, conv.lead_score or 0, conv.analysis.funnel_stage)
            return (conv_id, msgs_done, True)
    except Exception as exc:  # noqa: BLE001
        logger.error("Analyze fail conv %s: %s", conv_id, exc, exc_info=True)
        return (conv_id, msgs_done, False)


def analyze_all(db: Session, limit: int | None = None, force: bool = False, workers: int = 6) -> dict:
    """Chạy analysis cho conversation chưa có ConversationAnalysis (hoặc force=True).

    Song song `workers` hội thoại, mỗi cái session + commit riêng → khi bị kill/restart
    sẽ tự resume từ conversation chưa phân tích.
    """
    stmt = (
        select(Conversation)
        .outerjoin(ConversationAnalysis)
        .order_by(Conversation.started_at)
    )
    if not force:
        stmt = stmt.where(ConversationAnalysis.id.is_(None))
    if limit:
        stmt = stmt.limit(limit)
    conv_ids = [c.id for c in db.execute(stmt).scalars().all()]
    stats = {"conversations": 0, "messages": 0, "errors": 0}
    if not conv_ids:
        return stats
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = [ex.submit(_process_conversation, cid) for cid in conv_ids]
        for fut in as_completed(futures):
            _, msgs, ok = fut.result()
            stats["messages"] += msgs
            if ok:
                stats["conversations"] += 1
            else:
                stats["errors"] += 1
    return stats