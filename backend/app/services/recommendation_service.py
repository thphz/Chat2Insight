"""Recommendation service — đề xuất hành động follow-up / cải thiện bán hàng.

Nguyên tắc (plan.md §8): Rule-based trước, LLM sau (fallback rule khi LLM không khả dụng).
Hai cấp đề xuất:
- Conversation-level (FOLLOW_UP): hội thoại cần nhân viên chủ động liên hệ lại,
  kèm kịch bản theo objection. Xếp hạng theo lead_score.
- Business-level (IMPROVEMENT): cải thiện chung rút ra từ analytics
  (top objection, drop-off funnel, top lý do mất khách).
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm import LLMClient
from app.models import Conversation, ConversationAnalysis, Customer, Recommendation
from app.services import analytics_service

# Kịch bản follow-up theo objection (kịch bản nhân viên gửi lại khách).
_FOLLOWUP_SCRIPT = {
    "PRICE": "Chủ động liên hệ: tặng ưu đãi combo / giảm chi phí vận chuyển; nhấn mạnh giá trị "
    "'gà giống khỏe, tỷ lệ nuôi sống cao' để cân bằng khoản chi phí.",
    "QUALITY": "Gửi bằng chứng chất lượng (ảnh gà, đánh giá khách cũ) và tư vấn chế độ nuôi đúng "
    "cách để giảm rủi ro hao hụt sau khi nhận.",
    "DELIVERY": "Cam kết đóng gói chống sốc, bồi hoàn nếu gà chết khi vận chuyển, nêu thời gian "
    "giao cụ thể theo khu vực của khách.",
    "TRUST": "Gửi thông tin page, kinh nghiệm lâu năm, chính sách đặt cọc minh bạch và cam kết "
    "hỗ trợ sau bán (hướng dẫn nuôi miễn phí).",
    "QUANTITY": "Đề xuất gói nhỏ hơn (thử 50-100 con) để khách giảm rủi ro trước khi mua số lượng lớn.",
    "LOCATION": "Xác nhận lại khu vực giao hàng, nêu thời gian và chi phí vận chuyển cụ thể; "
    "nếu không ship được thì giới thiệu điểm lấy gần nhất.",
    "TIMING": "Ghi chú thời điểm khách hẹn quay lại, chủ động nhắc lại đúng lịch hẹn.",
    "NO_NEED": "Tôn trọng quyết định của khách; để lại lời mời khi có chương trình mới / giá tốt.",
    "COMPETITOR": "Không chê đối thủ; nêu điểm khác biệt (chất lượng, hỗ trợ sau bán) và tặng "
    "thêm giá trị để khách cân nhắc.",
    "DECISION_MAKER": "Hỗ trợ khách trình bày với người quyết định: gửi bảng giá, ưu đãi và "
    "thông tin chất lượng để khách dễ thuyết phục.",
}


def _priority_for_score(score: float | None) -> str:
    if score is None:
        return "low"
    if score >= 60:
        return "high"
    if score >= 40:
        return "medium"
    return "low"


def conversation_followup_recommendation(
    *,
    conversation_id: int,
    customer_id: int,
    customer_name: str | None,
    objection: str | None,
    objection_detail: str | None,
    summary: str | None,
    followup_reason: str | None,
    lead_score: float | None,
    purchase_probability: float | None,
    funnel_stage: str | None,
) -> dict:
    """Rule-based: đề xuất follow-up cho 1 hội thoại cần liên hệ lại."""
    script = _FOLLOWUP_SCRIPT.get(objection) if objection else None
    reason = followup_reason or (f"Khách có objection {objection}: {objection_detail}" if objection else "Khách quan tâm nhưng chưa quyết định")
    if script:
        content = (
            f"Liên hệ {customer_name or 'khách'}: {reason}. Kịch bản: {script}"
        )
    else:
        content = (
            f"Liên hệ {customer_name or 'khách'}: {reason}. "
            f"{summary or 'Hỏi lại nhu cầu và chốt thời gian xác nhận.'}"
        )
    return {
        "conversation_id": conversation_id,
        "customer_id": customer_id,
        "recommendation_type": "FOLLOW_UP",
        "content": content,
        "priority": _priority_for_score(lead_score),
        "meta": {
            "objection": objection,
            "objection_detail": objection_detail,
            "funnel_stage": funnel_stage,
            "lead_score": lead_score,
            "purchase_probability": purchase_probability,
        },
    }


def followup_recommendations(db: Session, limit: int = 10) -> list[dict]:
    """Top hội thoại cần follow-up, xếp theo lead_score giảm dần (chưa chốt)."""
    rows = db.execute(
        select(
            Conversation.id,
            Conversation.customer_id,
            Customer.name,
            ConversationAnalysis.objection,
            ConversationAnalysis.objection_detail,
            ConversationAnalysis.summary,
            ConversationAnalysis.followup_reason,
            Conversation.lead_score,
            Conversation.purchase_probability,
            ConversationAnalysis.funnel_stage,
        )
        .join(ConversationAnalysis, ConversationAnalysis.conversation_id == Conversation.id)
        .join(Customer, Customer.id == Conversation.customer_id)
        .where(
            ConversationAnalysis.followup_needed.is_(True),
            Conversation.conversion_status != "WON",
        )
        .order_by(Conversation.lead_score.desc().nullslast())
        .limit(limit)
    ).all()
    return [
        conversation_followup_recommendation(
            conversation_id=r.id,
            customer_id=r.customer_id,
            customer_name=r.name,
            objection=r.objection,
            objection_detail=r.objection_detail,
            summary=r.summary,
            followup_reason=r.followup_reason,
            lead_score=r.lead_score,
            purchase_probability=r.purchase_probability,
            funnel_stage=r.funnel_stage,
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Business-level recommendations (từ analytics)
# ---------------------------------------------------------------------------
_IMPROVEMENT_BY_OBJECTION = {
    "PRICE": "Điều chỉnh giá / làm gói combo + chi phí vận chuyển hấp dẫn; truyền thông giá trị "
    "'nuôi sống cao, hỗ trợ sau bán' để giảm áp lực so sánh giá.",
    "QUALITY": "Bổ sung bằng chứng chất lượng (ảnh, đánh giá khách cũ) vào kịch bản tư vấn; "
    "cải thiện quy trình nuôi để giảm phàn nàn.",
    "DELIVERY": "Rà soát quy trình đóng gói + thời gian giao; công khai chính sách bồi hoàn "
    "khi hao hụt vận chuyển.",
    "TRUST": "Tăng uy tín: chia sẻ feedback khách, cam kết đặt cọc minh bạch, hỗ trợ sau bán "
    "rõ ràng trong kịch bản.",
    "QUANTITY": "Bổ sung gói nhỏ (thử nghiệm) để hạ rào cản số lượng tối thiểu.",
    "LOCATION": "Mở rộng / công khai danh sách khu vực giao hàng và điểm nhận gần nhất.",
    "TIMING": "Thiết lập quy trình nhắc lại theo lịch hẹn cho khách chưa quyết định.",
    "NO_NEED": "Chạy lại chiến dịch nuôi gà cho phân khúc đã từng quan tâm khi có chương trình mới.",
    "COMPETITOR": "Xây khác biệt sản phẩm (giống khỏe, chăm sóc sau bán) thay vì cạnh tranh giá.",
    "DECISION_MAKER": "Chuẩn bị bộ tài liệu (bảng giá, ưu đãi, bằng chứng) để khách dễ thuyết phục "
    "người quyết định.",
}
_DROPOFF_ACTION = {
    "DECISION": "Rà soát lại kịch bản tư vấn ở bước chốt: xác nhận rõ đơn hàng, chi phí, địa chỉ "
    "và thời gian giao để khách yên tâm chốt.",
    "CONVERSION": "Chuẩn hóa quy trình xác nhận đơn (chốt, cọc, địa chỉ) để giảm tỷ lệ rớt ở "
    "bước cuối.",
}


def _business_recommendation(objection: str, count: int, percentage: float) -> dict:
    return {
        "conversation_id": None,
        "customer_id": None,
        "recommendation_type": "IMPROVEMENT",
        "content": (
            f"Rào cản lớn nhất là '{objection}' ({count} lượt, {percentage}% số khách dừng). "
            f"Khuyến nghị: {_IMPROVEMENT_BY_OBJECTION.get(objection, 'Phân tích sâu hơn nhóm này.')}"
        ),
        "priority": "high",
        "meta": {"objection": objection, "count": count, "percentage": percentage},
    }


def business_recommendations(db: Session, top_objects: int = 3) -> list[dict]:
    """Đề xuất cải thiện từ analytics: top objection + drop-off funnel."""
    out: list[dict] = []

    objections = analytics_service.objection_distribution(db)
    for o in objections[:top_objects]:
        out.append(_business_recommendation(o["objection"], o["count"], o["percentage"]))

    dropoff = analytics_service.dropoff(db)
    if dropoff:
        worst = max(dropoff, key=lambda d: d["dropoff_rate"])
        action = _DROPOFF_ACTION.get(worst["to_stage"])
        if worst["dropoff_rate"] > 0 and action:
            out.append(
                {
                    "conversation_id": None,
                    "customer_id": None,
                    "recommendation_type": "IMPROVEMENT",
                    "content": (
                        f"Khách rớt nhiều nhất ở bước {worst['to_stage']} "
                        f"({worst['dropoff_rate']}%). Khuyến nghị: {action}"
                    ),
                    "priority": "high",
                    "meta": {
                        "from_stage": worst["from_stage"],
                        "to_stage": worst["to_stage"],
                        "dropoff_rate": worst["dropoff_rate"],
                    },
                }
            )
    return out


# ---------------------------------------------------------------------------
# LLM enhancement (fallback rule)
# ---------------------------------------------------------------------------
def _llm_business_recommendations(db: Session, top_objects: int = 3) -> list[dict]:
    """Dùng LLM để viết lại đề xuất thành kịch bản cụ thể; lỗi → dùng rule."""
    objects = analytics_service.objection_distribution(db)[:top_objects]
    if not objects:
        return []
    stats = "; ".join(f"{o['objection']} {o['count']} lượt ({o['percentage']}%)" for o in objects)
    prompt = (
        "Fanpage bán gà giống đang mất khách vì các rào cản sau: " + stats + ".\n"
        "Viết 3 đề xuất hành động cụ thể (kịch bản xử lý, thứ tự ưu tiên) bằng tiếng Việt, "
        "mỗi đề xuất 1 câu. Trả JSON: {\"recommendations\": [\"...\", \"...\", \"...\"]}"
    )
    try:
        result = LLMClient().chat_json(prompt)
        texts = result.get("recommendations") or []
    except Exception:  # noqa: BLE001 — LLM optional, lỗi gì cũng fallback rule
        return []
    return [
        {
            "conversation_id": None,
            "customer_id": None,
            "recommendation_type": "IMPROVEMENT",
            "content": t,
            "priority": "medium",
            "meta": {"source": "llm"},
        }
        for t in texts
    ]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def build_recommendations(
    db: Session, limit: int = 10, use_llm: bool = False
) -> list[dict]:
    """Đề xuất kết hợp: business (rule + LLM optional) + top follow-up."""
    out = business_recommendations(db)
    if use_llm:
        out.extend(_llm_business_recommendations(db))
    out.extend(followup_recommendations(db, limit=limit))
    return out


def persist_recommendations(
    db: Session, items: list[dict], commit: bool = True
) -> list[Recommendation]:
    """Lưu đề xuất vào bảng recommendations (dùng trong pipeline/analysis)."""
    records = [
        Recommendation(
            conversation_id=item.get("conversation_id"),
            customer_id=item.get("customer_id"),
            recommendation_type=item["recommendation_type"],
            content=item["content"],
            priority=item["priority"],
        )
        for item in items
    ]
    db.add_all(records)
    if commit:
        db.commit()
    return records