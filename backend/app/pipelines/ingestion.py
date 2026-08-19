"""Pipeline ingestion: upsert conversation + message từ Facebook Graph API vào PostgreSQL.

Chống duplicate bằng upsert theo `platform_conversation_id` / `platform_message_id`.
Phân loại sender: from.id == page_id → agent/page; khác → customer; tin system → system.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Conversation, Customer, Message
from app.models.constants import SENDER_AGENT, SENDER_CUSTOMER, SENDER_SYSTEM

logger = logging.getLogger(__name__)

# Mẫu tin nhắn hệ thống do Facebook tự sinh (từ phía page)
_SYSTEM_PATTERNS = re.compile(
    r"(đã trả lời một quảng cáo|đã bắt đầu cuộc trò chuyện|đã gửi tin nhắn|"
    r"replied to an ad|started a conversation|sent a message|answered|đã trả lời)",
    re.IGNORECASE,
)


def parse_fb_time(value: str) -> datetime:
    """Parse thời gian Facebook ISO8601 -> datetime có timezone."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def classify_sender(from_id: str, page_id: str, content: str | None) -> str:
    """Phân loại người gửi: system (thông báo FB), agent (page), customer."""
    is_page = from_id == page_id
    if is_page and content and _SYSTEM_PATTERNS.search(content):
        return SENDER_SYSTEM
    return SENDER_AGENT if is_page else SENDER_CUSTOMER


def _msg_type(msg: dict) -> str:
    if msg.get("attachments"):
        return "attachment"
    return "text"


def upsert_customer(db: Session, fb_id: str, name: str | None) -> Customer:
    cust = db.execute(
        select(Customer).where(Customer.platform_customer_id == fb_id)
    ).scalar_one_or_none()
    if cust is None:
        cust = Customer(
            platform_customer_id=fb_id,
            name=name,
            total_conversations=0,
            total_messages=0,
            purchase_count=0,
            lifetime_value=0,
        )
        db.add(cust)
        db.flush()
    elif name and cust.name != name:
        cust.name = name
    return cust


def _upsert_message(db: Session, conv_id: int, msg: dict, page_id: str, page_name: str) -> Message | None:
    platform_id = msg.get("id")
    if not platform_id:
        return None
    m = db.execute(
        select(Message).where(Message.platform_message_id == platform_id)
    ).scalar_one_or_none()
    if m is not None:
        return m

    from_data = msg.get("from", {})
    sender_id = str(from_data.get("id", ""))
    sender_name = from_data.get("name")
    content = msg.get("message") or (sender_name or "")
    sender_type = classify_sender(sender_id, page_id, content)

    m = Message(
        conversation_id=conv_id,
        platform_message_id=platform_id,
        sender_type=sender_type,
        sender_id=sender_id,
        sender_name=sender_name,
        content=content,
        message_type=_msg_type(msg),
        timestamp=parse_fb_time(msg["created_time"]),
        raw_payload=msg,
    )
    db.add(m)
    return m


def ingest_conversation(
    db: Session,
    conv_data: dict,
    messages: list[dict],
    page_id: str,
    page_name: str,
) -> Conversation:
    """Upsert 1 hội thoại + toàn bộ message. Trả Conversation (đã flush)."""
    platform_conv_id = conv_data["id"]

    conv = db.execute(
        select(Conversation).where(
            Conversation.platform_conversation_id == platform_conv_id
        )
    ).scalar_one_or_none()

    # Xác định customer từ tin nhắn của khách (ưu tiên) hoặc tin đầu tiên
    customer_id = None
    first_ts = None
    last_ts = None
    n_customer = 0
    n_agent = 0

    if conv is not None:
        customer_id = conv.customer_id

    for msg in messages:
        ts = parse_fb_time(msg["created_time"])
        if first_ts is None or ts < first_ts:
            first_ts = ts
        if last_ts is None or ts > last_ts:
            last_ts = ts

        from_data = msg.get("from", {})
        sender_id = str(from_data.get("id", ""))
        content = msg.get("message") or ""
        stype = classify_sender(sender_id, page_id, content)
        if stype == SENDER_CUSTOMER:
            n_customer += 1
            if customer_id is None:
                cust = upsert_customer(db, sender_id, from_data.get("name"))
                customer_id = cust.id
        elif stype == SENDER_AGENT:
            n_agent += 1

    if customer_id is None:
        raise ValueError(
            f"Conversation {platform_conv_id}: không tìm thấy tin nhắn của khách để xác định customer"
        )

    if conv is None:
        conv = Conversation(
            customer_id=customer_id,
            platform_conversation_id=platform_conv_id,
            status="OPEN",
            conversion_status="NO_ACTION",
            lead_score=0.0,
            purchase_probability=0.0,
        )
        db.add(conv)
        db.flush()
    else:
        conv.customer_id = customer_id

    if first_ts is not None:
        conv.started_at = first_ts
        conv.ended_at = last_ts

    # Upsert messages rồi cập nhật counts (chống duplicate khi sync lại)
    for msg in messages:
        _upsert_message(db, conv.id, msg, page_id, page_name)

    conv.message_count = len(messages)
    conv.customer_message_count = n_customer
    conv.agent_message_count = n_agent
    db.flush()

    # Cập nhật tổng hợp cho customer
    cust = db.get(Customer, conv.customer_id)
    if cust:
        if cust.first_seen_at is None or (first_ts and first_ts < cust.first_seen_at):
            cust.first_seen_at = first_ts
        if last_ts and (cust.last_seen_at is None or last_ts > cust.last_seen_at):
            cust.last_seen_at = last_ts
        cust.total_messages = (
            db.execute(select(Message).where(Message.sender_id == cust.platform_customer_id))
            .scalars()
            .all().__len__()
        )
        cust.total_conversations = (
            db.execute(select(Conversation).where(Conversation.customer_id == cust.id))
            .scalars()
            .all().__len__()
        )

    db.flush()
    return conv


def sync_all_conversations(
    db: Session,
    svc,
    skip_existing: bool = False,
    max_messages: int | None = None,
    min_updated_time: datetime | None = None,
    logger_extra: dict | None = None,
) -> dict:
    """Sync hội thoại từ Facebook. Trả thống kê.

    skip_existing=True → bỏ qua hội thoại đã có trong DB.
    max_messages → giới hạn số tin/hội thoại (phòng hội thoại khổng lồ).
    min_updated_time → chỉ sync hội thoại có updated_time >= mốc này (cửa sổ thời gian).
    """
    stats = {"conversations": 0, "messages": 0, "customers": 0, "errors": 0, "skipped": 0, "old": 0, "no_customer": 0}
    seen_customers: set[str] = set()
    for conv_data in svc.get_conversations():
        conv_id = conv_data["id"]
        if min_updated_time is not None:
            upd = conv_data.get("updated_time")
            if upd:
                try:
                    if parse_fb_time(upd) < min_updated_time:
                        stats["old"] += 1
                        continue
                except (ValueError, TypeError):
                    pass
        if skip_existing:
            exists = db.execute(
                select(Conversation.id).where(
                    Conversation.platform_conversation_id == conv_id
                )
            ).scalar_one_or_none()
            if exists:
                stats["skipped"] += 1
                continue
        try:
            messages: list[dict] = []
            for msg in svc.get_messages(conv_id, max_messages=max_messages):
                messages.append(msg)
                if len(messages) % 500 == 0:
                    logger.info("  ... %s: đang lấy tin (%d)", conv_id, len(messages))
            if not messages:
                continue
            try:
                conv = ingest_conversation(db, conv_data, messages, svc.page_id, svc.page_name)
            except ValueError as exc:
                # Không có tin của khách (vd: chỉ tin hệ thống/auto-reply) → bỏ qua
                stats["no_customer"] += 1
                db.rollback()
                logger.info("Bỏ qua conversation %s: %s", conv_id, exc)
                continue
            db.commit()
            stats["conversations"] += 1
            stats["messages"] += len(messages)
            if conv.customer_id not in seen_customers:
                seen_customers.add(conv.customer_id)
                stats["customers"] += 1
            logger.info("Synced conversation %s (%d messages)", conv_id, len(messages))
        except Exception as exc:  # noqa: BLE001
            stats["errors"] += 1
            db.rollback()
            logger.error("Sync fail conversation %s: %s", conv_id, exc, exc_info=True)
    return stats