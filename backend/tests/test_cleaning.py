from app.pipelines.cleaning import (
    clean_message_content,
    detect_language,
    extract_phone,
    is_spam,
    normalize_vietnamese,
)


def test_normalize_preserves_diacritics():
    out = normalize_vietnamese("  Giá   bao NHIÊU   Em  ?!  ")
    assert "bao nhiêu" in out
    assert "á" in out  # không mất dấu


def test_normalize_chat_slang():
    out = normalize_vietnamese("giá bao nhieu vay shop")
    assert "giá bao nhiêu vậy shop" == out


def test_normalize_strips_url_and_emoji():
    out = normalize_vietnamese("xem thử https://fb.com/xem 😍 nhé")
    assert "https://" not in out
    assert "😍" not in out


def test_detect_language_vi():
    assert detect_language("giá bao nhiêu vậy") == "vi"


def test_detect_language_en():
    assert detect_language("how much is it") == "en"


def test_spam_detection():
    assert is_spam("soạn SMS TK nhận quà tặng miễn phí")
    assert not is_spam("giá gà bao nhiêu ạ")


def test_phone_extraction():
    assert extract_phone("liên hệ 0901234567 nhé") == "0901234567"
    assert extract_phone("sđt 0912 345 678") == "0912345678"
    assert extract_phone("không có sđt") is None


def test_clean_message():
    r = clean_message_content("giá con ga nhu the nao a")
    assert r["normalized"] == "giá con gà như thế nào a"
    assert r["language"] == "vi"
    assert r["is_spam"] is False
    assert r["phone"] is None