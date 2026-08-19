from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform_customer_id: str
    name: str | None
    first_seen_at: datetime
    last_seen_at: datetime
    total_conversations: int
    total_messages: int
    purchase_count: int
    lifetime_value: float


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender_type: str
    sender_id: str
    sender_name: str | None
    content: str | None
    message_type: str
    timestamp: datetime


class MessageAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    intent: str | None
    sentiment: str | None
    entities: dict
    model_used: str | None


class ConversationAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    objection: str | None
    objection_detail: str | None
    funnel_stage: str | None
    summary: str | None
    followup_needed: bool
    followup_reason: str | None
    model_used: str | None


class MessageDetailOut(MessageOut):
    analysis: MessageAnalysisOut | None = None


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform_conversation_id: str
    started_at: datetime
    ended_at: datetime | None
    message_count: int
    customer_message_count: int
    agent_message_count: int
    status: str
    conversion_status: str
    lead_score: float | None
    purchase_probability: float | None
    customer_name: str | None = None
    funnel_stage: str | None = None
    objection: str | None = None


class ConversationDetailOut(ConversationOut):
    customer: CustomerOut | None = None
    messages: list[MessageDetailOut] = []
    analysis: ConversationAnalysisOut | None = None


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    category: str | None
    unit: str | None
    price: float | None
    is_active: bool


class CountsOut(BaseModel):
    conversations: int
    messages: int
    customers: int
    customer_messages: int
    agent_messages: int


class SyncOut(BaseModel):
    status: str
    stats: dict