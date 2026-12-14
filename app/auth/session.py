from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.models.user import User


def get_current_user(db: Session, token: str):
    payload = decode_access_token(token)

    if not payload:
        return None

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        return None

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        return None

    return user
