"""Backfill conversion_status bằng rule (M6 conversion labeler).

Với các hội thoại đang NO_ACTION: nếu khách có dấu hiệu chốt đơn
(rule_purchase_indicators: chốt/đặt hàng/chuyển khoản/đặt cọc/địa chỉ...)
→ đánh WON + cập nhật funnel_stage = CONVERSION + lead_score. Nếu không → giữ NO_ACTION.

Chạy: cd backend && python ../scripts/label_conversion.py
"""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import select  # noqa: E402

from app.ai import rules  # noqa: E402
from app.ai.lead_score import score_lead  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.models import Conversation, ConversationAnalysis, Message  # noqa: E402
from app.models.constants import SENDER_CUSTOMER  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("label_conversion")


def main() -> int:
    won = 0
    checked = 0
    with SessionLocal() as db:
        convs = db.execute(
            select(Conversation).where(Conversation.conversion_status == "NO_ACTION")
        ).scalars().all()
        for conv in convs:
            checked += 1
            msgs = db.execute(
                select(Message).where(Message.conversation_id == conv.id)
            ).scalars().all()
            customer_texts = [
                m.content or "" for m in msgs if m.sender_type == SENDER_CUSTOMER
            ]
            if not rules.rule_purchase_indicators(customer_texts):
                continue
            # Khách chốt đơn → WON
            conv.conversion_status = "WON"
            analysis = conv.analysis
            if analysis is not None and analysis.funnel_stage != "CONVERSION":
                analysis.funnel_stage = "CONVERSION"
                analysis.objection = None
                analysis.objection_detail = None
            # Cập nhật lại lead score (chốt đơn = điểm cao)
            if analysis is not None:
                score, prob = score_lead(
                    customer_message_count=conv.customer_message_count,
                    agent_message_count=conv.agent_message_count,
                    duration_hours=0.0,
                    response_time_minutes=None,
                    intent_counts={},
                    entities=[],
                    sentiment=None,
                    objection=None,
                    funnel_stage="CONVERSION",
                )
                conv.lead_score = score
                conv.purchase_probability = prob
            won += 1
            logger.info("WON conv %s", conv.platform_conversation_id)
        db.commit()
    logger.info("Xong: checked=%d won=%d", checked, won)
    return 0


if __name__ == "__main__":
    sys.exit(main())