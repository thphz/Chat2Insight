"""Rule-based analysis — dùng làm fallback khi LLM không khả dụng / pattern rõ ràng.

Nguyên tắc (plan.md §8): Rule-based trước, ML/LLM sau. Các pattern dưới đây bao phủ
phần lớn tin nhắn bán gà thực tế, tiết kiệm chi phí LLM.
"""

from __future__ import annotations

import re

from app.pipelines.cleaning import normalize_vietnamese

# ---------------------------------------------------------------------------
# Intent rules
# Thứ tự ưu tiên: tín hiệu mạnh/đặc thù trước (chốt đơn, phàn nàn, giá) rồi mới
# đến các nhóm dễ nhầm (số lượng vs giao hàng). Không dùng số trần ("100 con"...) làm
# tín hiệu số lượng vì nó xuất hiện cả trong mua hàng — dùng câu hỏi số lượng.
# ---------------------------------------------------------------------------
_INTENT_RULES: list[tuple[str, list[str]]] = [
    ("PRICE_INQUIRY", ["giá bao nhiêu", "bao nhiêu tiền", "bao nhiêu giá", "giá ntn", "giá sao", "giá thế nào", "giá bn", "giá bảo nhiêu", "chi phí", "tiền một", "giá 1", "giá 1 con", "giá con", "giá gà", "bao nhiêu 1", "giá bao", "giá thế nào", "giá bao nhiêu vậy", "là bao nhiêu", "bảng giá", "giá bán", "giá thị trường", "\\bgiá\\s+\\d{2,4}"]),
    ("PRODUCT_INQUIRY", ["giống gì", "bán gà gì", "gà gì", "có những giống", "có giống nào"]),
    ("COMPLAINT", ["không hài lòng", "chết rồi", "bị chết", "yếu quá", "lỗi", "hỏng", "trả hàng", "hoàn tiền", "phàn nàn", "kém chất lượng", "chết gần hết", "chết hết", "bị chết", "chết mất"]),
    ("PURCHASE_INTENT", ["chốt", "đặt hàng", "đặt cọc", "chuyển khoản", "mua ngay", "mua luôn", "lấy hàng", "order", "đặt combo", "đặt gà", "gửi tiền", "địa chỉ nhận hàng", "số tài khoản", "stk", "xác nhận đơn", "gửi địa chỉ", "\\bđặt\\s+\\d{2,4}"]),
    ("QUANTITY_INQUIRY", ["bao nhiêu con", "số lượng", "lấy bao nhiêu", "bao con", "mấy con", "đặt bao nhiêu", "số con", "bao nhiêu gà", "cần bao nhiêu"]),
    ("DELIVERY_INQUIRY", ["ship", "giao hàng", "ship hàng", "vận chuyển", "gửi ra", "gửi hàng", "gửi qua", "gửi về", "chuyển hàng", "nhận hàng", "khu vực", "ở đâu", "tỉnh nào", "địa chỉ", "bình dương", "tphcm", "hồ chí minh", "hà nội", "đồng nai", "long an", "tiền giang", "cần thơ", "đà nẵng", "chuyển phát", "giao"]),
    ("FOLLOW_UP", ["còn không anh", "còn không em", "khi nào", "ngày mai", "mai có", "tuần sau", "tháng sau", "bao giờ", "khi nào có", "còn chương trình"]),
    ("AVAILABILITY", ["còn hàng", "còn không", "còn gà", "còn giống", "có hàng", "hết hàng", "còn sẵn", "còn combo", "còn sống", "có sẵn", "có gà", "bán không", "bán gà"]),
    ("SUPPORT", ["hướng dẫn", "cách nuôi", "tư vấn", "chăm sóc", "bệnh", "tiêm phòng", "uống thuốc", "ăn gì", "nuôi sao", "cách chăm"]),
]
_INTENT_COMPILED = [(k, [re.compile(p, re.IGNORECASE) for p in pats]) for k, pats in _INTENT_RULES]


def rule_intent(text: str) -> str | None:
    """Trả intent theo rule hoặc None nếu không khớp."""
    norm = normalize_vietnamese(text or "")
    if not norm:
        return None
    for intent, patterns in _INTENT_COMPILED:
        for pat in patterns:
            if pat.search(norm):
                return intent
    return None


# ---------------------------------------------------------------------------
# Entity rules
# ---------------------------------------------------------------------------
_QUANTITY_RE = re.compile(r"(\d{2,4})\s*(con|bộ|bao|combo|kg|trứng)", re.IGNORECASE)
_PRICE_RE = re.compile(r"(\d{3,})\s*(đ|nghìn|ngàn|k|triệu|tr)", re.IGNORECASE)
_PURE_QTY_RE = re.compile(r"\b(100|200|300|400|500|600|700|800|900|1000|1500|2000|5000)\b")
_LOCATION_MENTIONS = [
    "bình dương", "tphcm", "hồ chí minh", "hà nội", "đồng nai", "long an",
    "tiền giang", "cần thơ", "đà nẵng", "vĩnh long", "bến tre", "tây ninh",
    "bình phước", "sóc trăng", "an giang", "kiên giang", "bạc liêu", "cà mau",
    "bình thuận", "ninh thuận", "khánh hòa", "đắk lắk", "gia lai", "vũng tàu",
    "miền tây", "miền bắc", "miền nam", "miền trung",
]
_BREEDS = ["ai cập", "ri", "đông tảo", "tàu vàng", "ta vàng", "thả vườn", "hồ", "tè", "h'mông", "nòi"]


def rule_entities(text: str) -> dict:
    """Trích entity bằng rule. Trả dict {PRODUCT, QUANTITY, PRICE, LOCATION, AGE, BREED, PHONE}."""
    norm = normalize_vietnamese(text or "")
    out: dict[str, str | None] = {
        "PRODUCT": None, "QUANTITY": None, "PRICE": None,
        "LOCATION": None, "AGE": None, "BREED": None, "PHONE": None,
    }
    if not norm:
        return out
    q = _QUANTITY_RE.search(norm)
    if q:
        out["QUANTITY"] = f'{q.group(1)} {q.group(2).lower()}'
    else:
        pm = _PURE_QTY_RE.search(norm)
        if pm and "giá" not in norm and "bao nhiêu" not in norm:
            out["QUANTITY"] = pm.group(0)
    p = _PRICE_RE.search(norm)
    if p:
        out["PRICE"] = f'{p.group(1)} {p.group(2).lower()}'
    for loc in _LOCATION_MENTIONS:
        if loc in norm:
            out["LOCATION"] = loc.title()
            break
    for breed in _BREEDS:
        if breed in norm:
            out["BREED"] = breed.title()
            break
    age = re.search(r"(\d{1,3})\s*ngày( tuổi)?|mới nở", norm)
    if age:
        out["AGE"] = age.group(0)
    phone = re.search(r"(\+?84|0)\d{8,10}", text.replace(".", "").replace("-", "").replace(" ", ""))
    if phone:
        out["PHONE"] = phone.group(0)
    return out


# ---------------------------------------------------------------------------
# Sentiment rules (heuristic)
# ---------------------------------------------------------------------------
_POSITIVE_PATTERNS = [r"ok", r"được", r"tốt", r"ồn", r"chuẩn", r"chốt luôn", r"mua luôn", r"ok luôn"]
_NEGATIVE_PATTERNS = [
    r"đắt", r"mắc", r"cao", r"chê", r"kém", r"tệ", r"chết", r"yếu", r"lỗi", r"không được",
    r"thôi khỏi", r"không mua", r"hết tiền", r"hơi cao",
]
_HESITANT_PATTERNS = [r"suy nghĩ", r"cân nhắc", r"tính sau", r"khi nào", r"hỏi vợ", r"hỏi chồng", r"bàn"]


def rule_sentiment(text: str) -> str | None:
    norm = normalize_vietnamese(text or "").lower()
    if not norm:
        return None
    for p in _HESITANT_PATTERNS:
        if p in norm:
            return "HESITANT"
    for p in _NEGATIVE_PATTERNS:
        if p in norm:
            return "FRUSTRATED" if ("chết" in norm or "lỗi" in norm or "kém" in norm or "tệ" in norm) else "HESITANT"
    for p in _POSITIVE_PATTERNS:
        if p in norm:
            return "READY_TO_BUY" if ("chốt" in norm or "mua luôn" in norm or "ok luôn" in norm) else "INTERESTED"
    if "mua" in norm or "đặt" in norm or "chốt" in norm:
        return "READY_TO_BUY"
    return None


# ---------------------------------------------------------------------------
# Objection rules (conversation-level, dựa trên toàn bộ tin khách)
# ---------------------------------------------------------------------------
_OBJECTION_RULES: list[tuple[str, list[str]]] = [
    ("PRICE", ["giá cao", "giá hơi cao", "đắt", "mắc quá", "giảm giá", "bớt", "rẻ hơn", "có khuyến mãi", "giá mềm", "giá chát", "chi phí cao", "tiền hơi"]),
    ("QUALITY", ["chết", "yếu", "bệnh", "chất lượng", "nuôi sống", "nhỏ quá", "còi", "gà yếu", "sống sót"]),
    ("DELIVERY", ["ship không", "vận chuyển", "giao hàng", "chết khi", "rủi ro", "mất mát", "hư hao", "xa quá", "gửi lâu"]),
    ("TRUST", ["uy tín", "lừa", "thật không", "chắc chắn", "đặt cọc", "tiền tươi", "bao đảm", "bảo hành"]),
    ("QUANTITY", ["ít quá", "chỉ cần ít", "cần ít", "số lượng nhỏ", "nuôi thử ít"]),
    ("LOCATION", ["không ship", "tỉnh xa", "khu vực khác", "miền bắc", "miền tây", "bình dương không"]),
    ("TIMING", ["suy nghĩ", "cân nhắc", "tính sau", "tháng sau", "tuần sau", "tháng tới", "khi nào rảnh", "để từ từ", "hôm sau"]),
    ("NO_NEED", ["không cần", "thôi khỏi", "thôi ạ", "không mua nữa", "thôi không"]),
    ("COMPETITOR", ["bên khác", "chỗ khác", "chỗ kia", "rẻ hơn chỗ khác", "chỗ quen", "bạn bán rẻ hơn"]),
    ("DECISION_MAKER", ["hỏi vợ", "hỏi chồng", "hỏi gia đình", "bàn với", "để em hỏi", "để anh hỏi", "hỏi ba má", "hỏi ba mẹ"]),
]
_OBJECTION_COMPILED = [(k, [re.compile(p, re.IGNORECASE) for p in pats]) for k, pats in _OBJECTION_RULES]


def rule_objection(customer_texts: list[str]) -> tuple[str | None, str | None]:
    """Trả (objection, chi tiết) từ toàn bộ tin nhắn của khách."""
    joined = " ".join(normalize_vietnamese(t or "") for t in customer_texts).lower()
    if not joined:
        return None, None
    for objection, patterns in _OBJECTION_COMPILED:
        for pat in patterns:
            m = pat.search(joined)
            if m:
                return objection, m.group(0)
    return None, None


def rule_purchase_indicators(customer_texts: list[str]) -> bool:
    """Có dấu hiệu chốt đơn hàng không (dùng cho conversion labeler)."""
    joined = " ".join(normalize_vietnamese(t or "") for t in customer_texts).lower()
    return any(k in joined for k in ["chốt", "đặt hàng", "chuyển khoản", "đặt cọc", "ok luôn", "mua luôn", "gửi tiền"])