
import hashlib
import hmac
import secrets

from app.core.config import settings


def create_csrf_token(auth_token: str) -> str:
    """
    Create a CSRF token cryptographically bound to an
    authenticated session.
    """

    if not auth_token:
        raise ValueError("Authentication token is required.")

    nonce = secrets.token_urlsafe(32)

    message = f"csrf-v1:{auth_token}:{nonce}".encode("utf-8")

    signature = hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()

    return f"{nonce}.{signature}"


def verify_csrf_token(
    csrf_token: str,
    auth_token: str,
) -> bool:
    """
    Verify the CSRF token signature against the
    authentication session.
    """

    if not csrf_token or not auth_token:
        return False

    try:
        nonce, supplied_signature = csrf_token.rsplit(".", 1)

        if not nonce or len(supplied_signature) != 64:
            return False

        message = f"csrf-v1:{auth_token}:{nonce}".encode("utf-8")

        expected_signature = hmac.new(
            settings.jwt_secret_key.encode("utf-8"),
            message,
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(
            supplied_signature,
            expected_signature,
        )

    except (ValueError, TypeError):
        return False
