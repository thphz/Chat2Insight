"""Feature builder cho lead-score ML — biến conversation + analysis thành vector đặc trưng.

Chỉ dùng các đặc trưng đã có sẵn trong DB (M4 ingestion + M5 analysis), không cần
dữ liệu mới. Dùng chung cho training (ml/training/train_lead_score.py) và inference.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Conversation, ConversationAnalysis, Message, MessageAnalysis
from app.models.constants import ENTITY_TYPES, FUNNEL_STAGES, INTENTS, OBJECTIONS, SENTIMENTS

# Danh sách cột đặc trưng (thứ tự cố định → dùng cho model + lưu model).
FEATURE_COLUMNS: list[str] = (
    ["customer_message_count", "agent_message_count", "duration_hours", "followup_needed"]
    + [f"intent_{i}" for i in INTENTS]
    + [f"sentiment_{s}" for s in SENTIMENTS]
    + [f"has_{e}" for e in ENTITY_TYPES]
    + [f"stage_{s}" for s in FUNNEL_STAGES]
    + [f"obj_{o}" for o in OBJECTIONS]
)


def _msg_aggregates(db: Session, conv_id: int) -> tuple[dict[str, int], dict[str, int], dict[str, bool]]:
    """Tổng hợp intent counts, sentiment counts, entity presence từ MessageAnalysis."""
    intent_counts = {i: 0 for i in INTENTS}
    sentiment_counts = {s: 0 for s in SENTIMENTS}
    entity_presence = {e: False for e in ENTITY_TYPES}
    rows = db.execute(
        select(MessageAnalysis)
        .join(Message, Message.id == MessageAnalysis.message_id)
        .where(Message.conversation_id == conv_id)
    ).scalars().all()
    for a in rows:
        if a.intent in intent_counts:
            intent_counts[a.intent] += 1
        if a.sentiment in sentiment_counts:
            sentiment_counts[a.sentiment] += 1
        for e in (a.entities or {}):
            if e in entity_presence:
                entity_presence[e] = True
    return intent_counts, sentiment_counts, entity_presence


def conversation_features(
    conv: Conversation, analysis: ConversationAnalysis | None,
    intent_counts: dict[str, int], sentiment_counts: dict[str, int], entity_presence: dict[str, bool],
) -> list[float]:
    """Biến 1 hội thoại thành vector đặc trưng (khớp FEATURE_COLUMNS)."""
    duration_hours = 0.0
    if conv.started_at and conv.ended_at:
        duration_hours = max(0.0, (conv.ended_at - conv.started_at).total_seconds() / 3600)

    row: list[float] = [
        float(conv.customer_message_count),
        float(conv.agent_message_count),
        float(duration_hours),
        float(1.0 if analysis and analysis.followup_needed else 0.0),
    ]
    row += [float(intent_counts.get(i, 0)) for i in INTENTS]
    row += [float(sentiment_counts.get(s, 0)) for s in SENTIMENTS]
    row += [1.0 if entity_presence.get(e) else 0.0 for e in ENTITY_TYPES]
    row += [1.0 if analysis and analysis.funnel_stage == s else 0.0 for s in FUNNEL_STAGES]
    row += [1.0 if analysis and analysis.objection == o else 0.0 for o in OBJECTIONS]
    return row


def build_dataset(db: Session) -> tuple[list[list[float]], list[int], list[float]]:
    """Trả (X, y, rule_scores) với y = conversion_status == WON (1/0).

    rule_scores = lead_score hiện có trong DB (rule-based, M5) — dùng làm baseline để so sánh.
    """
    convs = db.execute(
        select(Conversation)
        .join(ConversationAnalysis, ConversationAnalysis.conversation_id == Conversation.id)
    ).scalars().all()

    X: list[list[float]] = []
    y: list[int] = []
    rule_scores: list[float] = []
    for conv in convs:
        analysis = db.execute(
            select(ConversationAnalysis).where(ConversationAnalysis.conversation_id == conv.id)
        ).scalar_one_or_none()
        if analysis is None:
            continue
        ic, sc, ep = _msg_aggregates(db, conv.id)
        X.append(conversation_features(conv, analysis, ic, sc, ep))
        y.append(1 if conv.conversion_status == "WON" else 0)
        rule_scores.append(float(conv.lead_score or 0.0))
    return X, y, rule_scores