"""Cleaning pipeline: chuẩn hóa tiếng Việt, phát hiện ngôn ngữ, lọc spam.

Quy tắc: KHÔNG xóa dấu tiếng Việt (data cần giữ nguyên nghĩa cho NLP/LLM).
Chỉ chuẩn hóa: lowercasing, collapse khoảng trắng, bỏ emoji/emoji-replace, chuẩn hóa
biến thể (khong/ko → không, etc.) dùng cho feature thống kê, không đổi nội dung gốc.
"""

from __future__ import annotations

import re

# Biến thể chat thường gặp trong Messenger (ánh xạ cho feature/normalized text).
# Chỉ dùng từ đủ dài / không mập mờ; KHÔNG dùng chữ cái đơn (a/e/c/m/s... vì mập mờ).
CHAT_NORMALIZE = {
    "ko": "không", "khong": "không", "k0": "không", "hok": "không",
    "dc": "được", "dk": "được", "đc": "được", "dcc": "được", "duoc": "được",
    "j": "gì", "gj": "gì", "gi": "gì", "khg": "không", "kh": "không",
    "ok": "ok", "okie": "ok", "bt": "bình thường", "bth": "bình thường",
    "ns": "nói", "nch": "nói chung", "ntn": "như thế nào", "sao": "sao",
    "bn": "bạn", "tui": "tôi", "mik": "mình", "minh": "mình", "chj": "chị",
    "vay": "vậy", "nhieu": "nhiêu", "nheu": "nhiều", "nhju": "nhiều",
    "ga": "gà", "nhu": "như", "the": "thế", "nao": "nào",
}

_WHITESPACE_RE = re.compile(r"\s+")
_EMOJI_RE = re.compile(
    r"[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\u2300-\U000023FF]"
)
_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_PHONE_RE = re.compile(r"(\+?84|0)\d{8,10}")

# Spam: từ khóa/pattern
_SPAM_PATTERNS = [
    r"\b(cskh|tổng đài)\b.*\b(soạn|sms|nhắn)\b",
    r"\b(trúng thưởng|trúng giải|quà tặng miễn phí)\b",
    r"\b(làm giàu|kiếm tiền nhanh|đầu tư)\b",
    r"\b(vay nóng|vay tiền nhanh|cho vay)\b",
]
_SPAM_RE = [re.compile(p, re.IGNORECASE) for p in _SPAM_PATTERNS]

# Từ khóa phát hiện tiếng Việt (mẫu)
_VIET_INDICATORS = re.compile(
    r"không|được|gì|này|nhé|nghen|à|á|ạ|ả|ã|ẳ|ẵ|ơ|ư|ớ|ợ|ờ|đó|bạn|em|anh|chị|shop|giá|con|nuôi|gà",
    re.IGNORECASE,
)


def normalize_vietnamese(text: str) -> str:
    """Chuẩn hóa text cho feature: lower, collapse whitespace, thay biến thể chat.

    Không sửa dấu; chỉ dùng cho thống kê/feature. Giữ content gốc trong DB.
    """
    if not text:
        return ""
    t = text.lower().strip()
    t = _URL_RE.sub(" ", t)
    t = _EMOJI_RE.sub(" ", t)
    t = _WHITESPACE_RE.sub(" ", t).strip()
    words = t.split()
    words = [CHAT_NORMALIZE.get(w, w) for w in words]
    return " ".join(words).strip()


def detect_language(text: str) -> str:
    """Trả về 'vi' / 'en' / 'other' (heuristic, đủ dùng cho pipeline)."""
    if not text:
        return "other"
    if _VIET_INDICATORS.search(text):
        return "vi"
    # text ASCII thuần, không có dấu, chữ latin
    if re.search(r"[a-z]", text, re.IGNORECASE):
        return "en"
    return "other"


def is_spam(text: str) -> bool:
    """Lọc tin nhắn spam thô sơ (pattern-based)."""
    if not text:
        return False
    t = text.lower()
    for p in _SPAM_RE:
        if p.search(t):
            return True
    return False


def extract_phone(text: str) -> str | None:
    m = _PHONE_RE.search(text.replace(".", "").replace("-", "").replace(" ", ""))
    return m.group(0) if m else None


def clean_message_content(content: str | None) -> dict:
    """Pipeline cleaning 1 tin nhắn → dict các đặc trưng."""
    if not content:
        return {"normalized": "", "language": "other", "is_spam": False, "phone": None}
    norm = normalize_vietnamese(content)
    return {
        "normalized": norm,
        "language": detect_language(content),
        "is_spam": is_spam(content),
        "phone": extract_phone(content),
    }