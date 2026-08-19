"""Conversation-level AI analysis: objection, funnel stage, summary, followup.

Một lần gọi LLM cho cả hội thoại (chỉ dùng tin của KHÁCH), fallback rule.
"""

from __future__ import annotations

from app.ai import rules
from app.ai.llm import LLMClient, LLMUnavailableError
from app.models.constants import FUNNEL_STAGES, OBJECTIONS

_OBJECTIONS_STR = ", ".join(OBJECTIONS)
_STAGES_STR = ", ".join(FUNNEL_STAGES)

_CONV_PROMPT_TEMPLATE = """Phân tích hội thoại bán hàng tiếng Việt giữa khách hàng và fanpage bán gà giống.

Các tin nhắn của KHÁCH HÀNG (theo thứ tự):
{messages}

Trả về JSON đúng schema (không thêm văn bản):
{{
  "objection": một trong {objections} hoặc null nếu không có,
  "objection_detail": chuỗi ngắn trích nguyên lý do (tiếng Việt) hoặc null,
  "funnel_stage": một trong {stages},
  "summary": tóm tắt 1-2 câu tiếng Việt về nhu cầu và tình trạng khách,
  "followup_needed": true/false (khách cần nhân viên chủ động liên hệ lại không),
  "followup_reason": lý do follow-up hoặc null
}}

Lưu ý: khách đã chốt đơn (đặt hàng/chuyển khoản/xác nhận địa chỉ) → funnel_stage=CONVERSION,
objection=null. Khách chỉ hỏi rồi dừng/có dấu hiệu do dự → funnel_stage=LOST, followup_needed=true.
"""


def _fallback_conversation_analysis(customer_texts: list[str]) -> dict:
    objection, detail = rules.rule_objection(customer_texts)
    has_purchase = rules.rule_purchase_indicators(customer_texts)
    if has_purchase:
        return {
            "objection": None,
            "objection_detail": None,
            "funnel_stage": "CONVERSION",
            "summary": "Khách có dấu hiệu chốt đơn.",
            "followup_needed": False,
            "followup_reason": None,
            "source": "rule",
        }
    if objection:
        return {
            "objection": objection,
            "objection_detail": detail,
            "funnel_stage": "LOST",
            "summary": f"Khách dừng lại vì vấn đề {objection.lower()}.",
            "followup_needed": True,
            "followup_reason": f"Khách có objection {objection}: {detail}",
            "source": "rule",
        }
    if not customer_texts:
        return {
            "objection": None, "objection_detail": None, "funnel_stage": "AWARENESS",
            "summary": "Chưa có tin nhắn của khách.", "followup_needed": False,
            "followup_reason": None, "source": "rule",
        }
    return {
        "objection": None, "objection_detail": None, "funnel_stage": "CONSIDERATION",
        "summary": "Khách quan tâm nhưng chưa rõ nhu cầu cuối.", "followup_needed": True,
        "followup_reason": "Khách quan tâm nhưng chưa quyết định", "source": "rule",
    }


def analyze_conversation(customer_texts: list[str]) -> dict:
    """Phân tích cả hội thoại → objection, funnel_stage, summary, followup."""
    texts = [t for t in customer_texts if t and t.strip()]
    try:
        llm = LLMClient()
        messages_block = "\n".join(f"- {t[:300]}" for t in texts) or "(không có tin khách)"
        prompt = _CONV_PROMPT_TEMPLATE.format(
            messages=messages_block,
            objections=_OBJECTIONS_STR,
            stages=_STAGES_STR,
        )
        result = llm.chat_json(prompt)
        objection = result.get("objection") or None
        if objection and objection not in OBJECTIONS:
            objection = None
        stage = result.get("funnel_stage") or "AWARENESS"
        if stage not in FUNNEL_STAGES:
            stage = "AWARENESS"
        return {
            "objection": objection,
            "objection_detail": result.get("objection_detail"),
            "funnel_stage": stage,
            "summary": result.get("summary"),
            "followup_needed": bool(result.get("followup_needed", False)),
            "followup_reason": result.get("followup_reason"),
            "source": "llm",
        }
    except LLMUnavailableError:
        return _fallback_conversation_analysis(texts)