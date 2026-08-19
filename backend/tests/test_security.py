from app.core.security import create_access_token, decode_token, hash_password, verify_password


def test_hash_and_verify_password():
    hashed = hash_password("secret123")
    assert hashed != "secret123"
    assert verify_password("secret123", hashed)
    assert not verify_password("wrong", hashed)


def test_jwt_roundtrip():
    token = create_access_token("admin")
    assert decode_token(token) == "admin"


def test_jwt_invalid_token():
    assert decode_token("garbage.token.value") is None