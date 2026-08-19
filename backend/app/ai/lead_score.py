"""Lead scoring (rule-based trước; ML thay thế ở M8 khi có label).

Input: các đặc trưng hội thoại (đã có từ ingestion + analysis).
Output: lead_score 0-100 và purchase_probability 0-1.
"""

from __future__ import annotations

from app.models.constants import (
    FUNNEL_STAGES,
    INTENTS,
    OBJECTIONS,
    SENTIMENTS,
)


def _clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))


def score_lead(
    *,
    customer_message_count: int,
    agent_message_count: int,
    duration_hours: float,
    response_time_minutes: float | None,
    intent_counts: dict[str, int],
    entities: list[dict],
    sentiment: str | None,
    objection: str | None,
    funnel_stage: str | None,
) -> tuple[float, float]:
    """Trả (lead_score 0-100, purchase_probability 0-1).

    Heuristic: tích lũy điểm theo tín hiệu quan tâm; penalty theo objection/thiếu follow-up.
    """
    score = 30.0  # điểm nền — đã có hội thoại

    # Tín hiệu tích cực
    if customer_message_count >= 2:
        score += 10
    if customer_message_count >= 4:
        score += 10
    if intent_counts.get("PRICE_INQUIRY"):
        score += 10  # đã chạm tới giá
    if intent_counts.get("QUANTITY_INQUIRY"):
        score += 15  # hỏi số lượng = nhu cầu rõ
    if intent_counts.get("PURCHASE_INTENT"):
        score += 20
    if intent_counts.get("DELIVERY_INQUIRY"):
        score += 5  # quan tâm hậu cần = sắp quyết định
    if any(e.get("QUANTITY") or e.get("PRODUCT") for e in entities):
        score += 10

    # Trạng thái cảm xúc
    if sentiment == "READY_TO_BUY":
        score += 20
    elif sentiment == "INTERESTED":
        score += 8
    elif sentiment == "HESITANT":
        score -= 5
    elif sentiment == "FRUSTRATED":
        score -= 15

    # Objection — tín hiệu trái chiều
    if objection in (OBJECTIONS):
        score -= 25 if objection in ("PRICE", "TRUST") else 15
    if funnel_stage == "CONVERSION":
        score += 25
    elif funnel_stage == "LOST":
        score -= 10

    # Phản hồi nhanh từ nhân viên
    if response_time_minutes is not None and response_time_minutes < 30:
        score += 5

    score = _clamp(score)
    # Map score -> probability bằng sigmoid đơn giản
    probability = 1.0 / (1.0 + __import__("math").exp(-(score - 50) / 18))
    return round(score, 1), round(probability, 3)


def expected_funnel_rank(stage: str | None) -> int:
    return FUNNEL_STAGES.index(stage) if stage in FUNNEL_STAGES else 0