"""Taxonomy chuẩn cho Chat2Insight — phải dùng đúng các giá trị này trong prompt LLM và code."""

# --- Intent (message-level) ---
INTENTS = [
    "PRICE_INQUIRY",
    "PRODUCT_INQUIRY",
    "QUANTITY_INQUIRY",
    "DELIVERY_INQUIRY",
    "AVAILABILITY",
    "PURCHASE_INTENT",
    "SUPPORT",
    "COMPLAINT",
    "FOLLOW_UP",
    "OTHER",
]

# --- Objection (conversation-level) ---
OBJECTIONS = [
    "PRICE",
    "QUALITY",
    "DELIVERY",
    "TRUST",
    "QUANTITY",
    "LOCATION",
    "TIMING",
    "NO_NEED",
    "COMPETITOR",
    "DECISION_MAKER",
    "OTHER",
]

# --- Sentiment / emotion ---
SENTIMENTS = [
    "INTERESTED",
    "UNCERTAIN",
    "HESITANT",
    "FRUSTRATED",
    "READY_TO_BUY",
    "NEUTRAL",
]

# --- Funnel stage (conversation-level) ---
FUNNEL_STAGES = ["AWARENESS", "CONSIDERATION", "DECISION", "CONVERSION", "LOST"]

# --- Entity types ---
ENTITY_TYPES = [
    "PRODUCT",
    "QUANTITY",
    "PRICE",
    "LOCATION",
    "DATE",
    "PHONE",
    "DELIVERY",
    "AGE",
    "BREED",
]

# --- Conversation status ---
CONVERSATION_STATUSES = ["OPEN", "CLOSED"]

# --- Conversion status ---
CONVERSION_STATUSES = ["NO_ACTION", "WON", "LOST", "IN_PROGRESS"]

# --- Sender types ---
SENDER_CUSTOMER = "customer"
SENDER_AGENT = "agent"
SENDER_SYSTEM = "system"
SENDER_TYPES = [SENDER_CUSTOMER, SENDER_AGENT, SENDER_SYSTEM]