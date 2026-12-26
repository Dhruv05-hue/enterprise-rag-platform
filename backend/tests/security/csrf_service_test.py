
from app.security.csrf_service import (
    create_csrf_token,
    verify_csrf_token,
)


def test_create_csrf_token_returns_token():
    token = create_csrf_token("session-token")

    assert isinstance(token, str)
    assert "." in token


def test_verify_csrf_token_accepts_valid_token():
    session = "session-token"
    csrf_token = create_csrf_token(session)

    assert verify_csrf_token(csrf_token, session) is True


def test_verify_csrf_token_rejects_different_session():
    csrf_token = create_csrf_token("session-one")

    assert verify_csrf_token(
        csrf_token,
        "session-two",
    ) is False


def test_verify_csrf_token_rejects_tampered_token():
    session = "session-token"
    csrf_token = create_csrf_token(session)

    tampered_token = csrf_token + "x"

    assert verify_csrf_token(
        tampered_token,
        session,
    ) is False


def test_verify_csrf_token_rejects_missing_values():
    assert verify_csrf_token("", "session-token") is False
    assert verify_csrf_token("token", "") is False


def test_verify_csrf_token_rejects_malformed_token():
    assert verify_csrf_token(
        "invalid-token-format",
        "session-token",
    ) is False
