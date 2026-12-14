from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)


def test_password_hashing():
    password = "TestPassword123!"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)


def test_wrong_password():
    hashed = hash_password("TestPassword123!")

    assert not verify_password("WrongPassword123!", hashed)


def test_jwt_generation():
    token = create_access_token(123)
    payload = decode_access_token(token)

    assert payload is not None
    assert payload["sub"] == "123"


def test_invalid_jwt():
    token = create_access_token(123)

    assert decode_access_token(token + "invalid") is None
