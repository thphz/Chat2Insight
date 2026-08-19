"""Message-level AI analysis: intent + sentiment + entities (một lần gọi LLM, fallback rule)."""

from __future__ import annotations

import re

from app.ai import rules
from app.ai.llm import LLMClient, LLMUnavailableError
from app.models.constants import ENTITY_TYPES, INTENTS, SENTIMENTS

# Tin nhắn tầm thường (chào/hỏi thăm/ok/địa danh ngắn) — không tốn LLM, đánh OTHER/NEUTRAL.
_TRIVIAL_WORDS = {
    "ok", "okay", "oke", "okie", "dạ", "vâng", "ừ", "ừm", "uh", "à", "vậy", "rồi",
    "đc", "được", "cảm ơn", "cám ơn", "thanks", "thank", "thankyou", "hi", "hello",
    "chào", "xin chào", "alo", "bye", "tạm biệt", "em", "anh", "chị",
}
_TRIVIAL_RE = re.compile(r"^[\w\s.,!?ạàảãáắằẳẵặấầẩẫậéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵđ]+$")


def _is_trivial(text: str) -> bool:
    """True nếu tin nhắn chỉ gồm từ chào/hỏi thăm/ok — đánh giá không cần LLM."""
    t = text.strip().lower().strip(".,!?; ")
    if not t or len(t) <= 2:
        return True
    tokens = re.findall(r"[\wà-ỹ]+", t)
    return bool(tokens) and all(w in _TRIVIAL_WORDS for w in tokens)

# Prompt yêu cầu LLM trả JSON với schema cố định
_MESSAGE_PROMPT_TEMPLATE = """Phân tích tin nhắn bán hàng tiếng Việt sau của KHÁCH HÀNG.

Tin nhắn: {message}

Trả về JSON đúng schema (không thêm văn bản):
{{
  "intent": một trong {intents},
  "sentiment": một trong {sentiments},
  "entities": {{ mỗi key thuộc {entity_types} hoặc bỏ trống }}
}}

Lưu ý: chỉ trả entities CÓ trong tin nhắn; giá trị là chuỗi ngắn gọn.
"""

_INTENTS_STR = ", ".join(INTENTS)
_SENTIMENTS_STR = ", ".join(SENTIMENTS)
_ENTITIES_STR = ", ".join(ENTITY_TYPES)


def _fallback_message_analysis(text: str) -> dict:
    """Dùng rule-based khi LLM không khả dụng."""
    intent = rules.rule_intent(text) or "OTHER"
    sentiment = rules.rule_sentiment(text) or "NEUTRAL"
    entities = rules.rule_entities(text)
    return {
        "intent": intent,
        "sentiment": sentiment,
        "entities": {k: v for k, v in entities.items() if v},
        "source": "rule",
    }


def analyze_message(text: str) -> dict:
    """Phân tích 1 tin nhắn của khách → {intent, sentiment, entities, source}."""
    if not text or not text.strip():
        return {"intent": "OTHER", "sentiment": "NEUTRAL", "entities": {}, "source": "skip"}

    if _is_trivial(text):
        return {"intent": "OTHER", "sentiment": "NEUTRAL", "entities": {}, "source": "rule"}

    # Rule fallback nhanh cho pattern rõ
    rule_intent = rules.rule_intent(text)
    if rule_intent in ("PURCHASE_INTENT", "PRICE_INQUIRY", "DELIVERY_INQUIRY"):
        rule_entities = rules.rule_entities(text)
        # Nếu rule đủ (intent + ít nhất 1 entity) → không tốn LLM
        if any(rule_entities.values()):
            return {
                "intent": rule_intent,
                "sentiment": rules.rule_sentiment(text) or "NEUTRAL",
                "entities": {k: v for k, v in rule_entities.items() if v},
                "source": "rule",
            }

    try:
        llm = LLMClient()
        prompt = _MESSAGE_PROMPT_TEMPLATE.format(
            message=text,
            intents=_INTENTS_STR,
            sentiments=_SENTIMENTS_STR,
            entity_types=_ENTITIES_STR,
        )
        result = llm.chat_json(prompt)
        intent = result.get("intent", "OTHER")
        sentiment = result.get("sentiment", "NEUTRAL")
        entities = result.get("entities", {}) or {}
        if intent not in INTENTS:
            intent = rule_intent or "OTHER"
        if sentiment not in SENTIMENTS:
            sentiment = rules.rule_sentiment(text) or "NEUTRAL"
        entities = {k: str(v) for k, v in entities.items() if k in ENTITY_TYPES and v}
        return {"intent": intent, "sentiment": sentiment, "entities": entities, "source": "llm"}
    except LLMUnavailableError:
        return _fallback_message_analysis(text)