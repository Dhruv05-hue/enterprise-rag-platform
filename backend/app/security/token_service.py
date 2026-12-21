
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

from app.core.config import settings


def create_access_token(
    user_id: int,
    expires_delta: timedelta | None = None
) -> str:
    """
    Create a signed JWT access token for an authenticated user.
    """

    if user_id <= 0:
        raise ValueError("Invalid user ID.")

    now = datetime.now(timezone.utc)

    expiration = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(
            minutes=settings.access_token_expire_minutes
        )
    )

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expiration,
        "type": "access"
    }

    token = jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm
    )

    return token


def verify_access_token(token: str) -> int | None:
    """
    Verify JWT signature and expiration.

    Returns the authenticated user ID if valid.
    Returns None if the token is invalid or expired.
    """

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm]
        )

        if payload.get("type") != "access":
            return None

        subject = payload.get("sub")

        if not isinstance(subject, str):
            return None

        user_id = int(subject)

        if user_id <= 0:
            return None

        return user_id

    except (JWTError, ValueError, TypeError):
        return None
