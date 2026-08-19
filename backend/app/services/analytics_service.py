"""Behavioral analytics: funnel, drop-off, objection distribution, lost-customer reasons.

Chạy trên dữ liệu conversation_analysis + conversation (đã có từ M5). "Vì sao khách
không mua" = nhóm các hội thoại LOST theo objection + objection_detail.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Conversation, ConversationAnalysis, Customer
from app.models.constants import FUNNEL_STAGES

# Thứ tự funnel: AWARENESS -> CONSIDERATION -> DECISION -> CONVERSION (LOST là nhánh rời)


def funnel_distribution(db: Session) -> list[dict]:
    """Số hội thoại theo từng funnel_stage (từ conversation_analysis)."""
    rows = dict(
        db.execute(
            select(ConversationAnalysis.funnel_stage, func.count()).group_by(
                ConversationAnalysis.funnel_stage
            )
        ).all()
    )
    total = sum(rows.values()) or 1
    return [
        {
            "stage": s,
            "count": rows.get(s, 0),
            "percentage": round(100.0 * rows.get(s, 0) / total, 1),
        }
        for s in FUNNEL_STAGES
    ]


def dropoff(db: Session) -> list[dict]:
    """Drop-off giữa các bước funnel (khách dừng ở đâu)."""
    dist = {d["stage"]: d["count"] for d in funnel_distribution(db)}
    result = []
    prev = dist.get("AWARENESS", 0)
    for stage in FUNNEL_STAGES[1:]:
        cur = dist.get(stage, 0)
        dropped = prev - cur
        rate = round(100.0 * dropped / prev, 1) if prev else 0.0
        result.append(
            {
                "from_stage": FUNNEL_STAGES[FUNNEL_STAGES.index(stage) - 1],
                "to_stage": stage,
                "entered": prev,
                "dropped": max(dropped, 0),
                "dropoff_rate": max(rate, 0.0),
            }
        )
        prev = cur
    return result


def objection_distribution(db: Session) -> list[dict]:
    """Phân bố objection (objection = lý do khách dừng)."""
    rows = db.execute(
        select(ConversationAnalysis.objection, func.count())
        .where(ConversationAnalysis.objection.is_not(None))
        .group_by(ConversationAnalysis.objection)
        .order_by(func.count().desc())
    ).all()
    total = sum(r[1] for r in rows) or 1
    return [
        {"objection": k, "count": v, "percentage": round(100.0 * v / total, 1)} for k, v in rows
    ]


def lost_customer_reasons(
    db: Session, limit: int = 10, min_count: int = 1
) -> list[dict]:
    """Top lý do "không mua": nhóm hội thoại LOST/DECISION theo objection + objection_detail.

    Trả mỗi nhóm: objection, objection_detail, count, ví dụ 1 khách + conversation id.
    """
    stmt = (
        select(
            ConversationAnalysis.objection,
            ConversationAnalysis.objection_detail,
            func.count().label("cnt"),
        )
        .join(Conversation, Conversation.id == ConversationAnalysis.conversation_id)
        .where(
            ConversationAnalysis.objection.is_not(None),
            ConversationAnalysis.funnel_stage.in_(["LOST", "DECISION", "CONSIDERATION"]),
        )
        .group_by(ConversationAnalysis.objection, ConversationAnalysis.objection_detail)
        .order_by(func.count().desc())
        .limit(limit)
    )
    groups = db.execute(stmt).all()
    if min_count > 1:
        groups = [g for g in groups if g.cnt >= min_count]

    result = []
    for objection, detail, cnt in groups:
        # Ví dụ: 1 hội thoại trong nhóm này
        example = db.execute(
            select(
                Customer.name,
                Conversation.platform_conversation_id,
                Conversation.lead_score,
                Conversation.purchase_probability,
            )
            .select_from(ConversationAnalysis)
            .join(Conversation, Conversation.id == ConversationAnalysis.conversation_id)
            .join(Customer, Customer.id == Conversation.customer_id)
            .where(
                ConversationAnalysis.objection == objection,
                ConversationAnalysis.objection_detail == detail,
            )
            .order_by(Conversation.lead_score.desc().nullslast())
            .limit(1)
        ).first()
        result.append(
            {
                "objection": objection,
                "objection_detail": detail,
                "count": cnt,
                "example": {
                    "customer_name": example[0] if example else None,
                    "conversation_id": example[1] if example else None,
                    "lead_score": example[2] if example else None,
                    "purchase_probability": example[3] if example else None,
                },
            }
        )
    return result


def insights_summary(db: Session) -> dict:
    """Tóm tắt cấp cao: conversion rate, lost rate, top objection, follow-up cần xử lý."""
    total = db.execute(select(func.count()).select_from(Conversation)).scalar() or 0
    total_analyzed = db.execute(
        select(func.count()).select_from(ConversationAnalysis)
    ).scalar() or 0
    if not total_analyzed:
        return {"total_conversations": total, "analyzed": 0}

    stage_counts = dict(
        db.execute(
            select(ConversationAnalysis.funnel_stage, func.count()).group_by(
                ConversationAnalysis.funnel_stage
            )
        ).all()
    )
    conversion = stage_counts.get("CONVERSION", 0)
    lost = stage_counts.get("LOST", 0)
    followup = db.execute(
        select(func.count()).select_from(ConversationAnalysis).where(
            ConversationAnalysis.followup_needed.is_(True)
        )
    ).scalar() or 0

    objections = objection_distribution(db)
    return {
        "total_conversations": total,
        "analyzed": total_analyzed,
        "conversion_count": conversion,
        "conversion_rate": round(100.0 * conversion / total_analyzed, 1),
        "lost_count": lost,
        "lost_rate": round(100.0 * lost / total_analyzed, 1),
        "followup_needed": followup,
        "top_objection": objections[0] if objections else None,
    }