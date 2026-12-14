from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token
)


class AuthenticationError(Exception):
    pass


def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str
) -> User:

    full_name = full_name.strip()
    email = email.strip().lower()

    if not full_name:
        raise ValueError("Full name is required.")

    if len(full_name) > 100:
        raise ValueError("Full name must be 100 characters or fewer.")

    if not email or "@" not in email:
        raise ValueError("A valid email address is required.")

    if len(email) > 255:
        raise ValueError("Email must be 255 characters or fewer.")

    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 UTF-8 bytes.")

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise AuthenticationError("An account with this email already exists.")

    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(password)
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError:
        db.rollback()
        raise AuthenticationError(
            "An account with this email already exists."
        )


def login_user(
    db: Session,
    email: str,
    password: str
) -> dict:

    email = email.strip().lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if not user or not verify_password(password, user.password_hash):
        raise AuthenticationError("Invalid email or password.")

    if not user.is_active:
        raise AuthenticationError("This account is inactive.")

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user.id,
        "full_name": user.full_name,
        "email": user.email
    }
