
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

from app.core.config import settings


def create_access_token(
    user_id: int,
    expires_delta: timedelta | None = None,
    *,
    token_version: int = 0,
) -> str:
    """
    Create a signed JWT access token for an authenticated user.
    """

    if user_id <= 0:
        raise ValueError("Invalid user ID.")

    if (
        not isinstance(token_version, int)
        or isinstance(token_version, bool)
        or token_version < 0
    ):
        raise ValueError("Invalid token version.")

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
        "type": "access",
        "ver": token_version,
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def verify_access_token_with_version(
    token: str,
) -> tuple[int, int] | None:
    """
    Verify JWT signature, expiration, token type and version.

    Returns (user_id, token_version) if valid.
    Returns None if invalid or expired.
    """

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )

        if payload.get("type") != "access":
            return None

        subject = payload.get("sub")
        token_version = payload.get("ver")

        if not isinstance(subject, str):
            return None

        if (
            not isinstance(token_version, int)
            or isinstance(token_version, bool)
            or token_version < 0
        ):
            return None

        user_id = int(subject)

        if user_id <= 0:
            return None

        return user_id, token_version

    except (JWTError, ValueError, TypeError):
        return None


def verify_access_token(token: str) -> int | None:
    """
    Backward-compatible verification function.

    Returns only the user ID if the token is valid.
    """

    result = verify_access_token_with_version(token)

    if result is None:
        return None

    user_id, _ = result
    return user_id
