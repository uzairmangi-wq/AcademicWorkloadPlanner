import pytest

from app.auth.service import (
    register_user,
    login_user,
    AuthenticationError
)
from app.auth.session import get_current_user


def test_user_registration(db):
    user = register_user(
        db,
        "Test Student",
        "student@example.com",
        "TestPassword123!"
    )

    assert user.id is not None
    assert user.email == "student@example.com"
    assert user.password_hash != "TestPassword123!"


def test_duplicate_email(db):
    register_user(
        db,
        "Test Student",
        "student@example.com",
        "TestPassword123!"
    )

    with pytest.raises(AuthenticationError):
        register_user(
            db,
            "Another Student",
            "student@example.com",
            "AnotherPassword123!"
        )


def test_successful_login(db):
    user = register_user(
        db,
        "Test Student",
        "student@example.com",
        "TestPassword123!"
    )

    result = login_user(
        db,
        "student@example.com",
        "TestPassword123!"
    )

    assert result["access_token"]
    assert result["user_id"] == user.id


def test_wrong_password(db):
    register_user(
        db,
        "Test Student",
        "student@example.com",
        "TestPassword123!"
    )

    with pytest.raises(AuthenticationError):
        login_user(
            db,
            "student@example.com",
            "WrongPassword123!"
        )


def test_jwt_current_user(db):
    user = register_user(
        db,
        "Test Student",
        "student@example.com",
        "TestPassword123!"
    )

    result = login_user(
        db,
        "student@example.com",
        "TestPassword123!"
    )

    current_user = get_current_user(
        db,
        result["access_token"]
    )

    assert current_user is not None
    assert current_user.id == user.id


def test_invalid_token_returns_no_user(db):
    current_user = get_current_user(
        db,
        "this-is-not-a-valid-token"
    )

    assert current_user is None


def test_inactive_user_returns_no_user(db):
    user = register_user(
        db,
        "Test Student",
        "student@example.com",
        "TestPassword123!"
    )

    result = login_user(
        db,
        "student@example.com",
        "TestPassword123!"
    )

    user.is_active = False
    db.commit()

    current_user = get_current_user(
        db,
        result["access_token"]
    )

    assert current_user is None
