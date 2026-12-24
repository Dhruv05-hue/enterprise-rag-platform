
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.core.config import settings
from app.security.token_service import (
    create_access_token,
    verify_access_token,
)


def create_custom_token(payload):
    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def test_create_access_token_rejects_zero_user_id():
    with pytest.raises(ValueError, match="Invalid user ID"):
        create_access_token(0)


def test_create_access_token_rejects_negative_user_id():
    with pytest.raises(ValueError, match="Invalid user ID"):
        create_access_token(-1)


def test_verify_token_rejects_wrong_token_type():
    now = datetime.now(timezone.utc)

    token = create_custom_token({
        "sub": "123",
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "type": "refresh",
    })

    assert verify_access_token(token) is None


def test_verify_token_rejects_non_string_subject():
    now = datetime.now(timezone.utc)

    token = create_custom_token({
        "sub": 123,
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "type": "access",
    })

    assert verify_access_token(token) is None


@pytest.mark.parametrize("subject", ["0", "-1"])
def test_verify_token_rejects_non_positive_subject(subject):
    now = datetime.now(timezone.utc)

    token = create_custom_token({
        "sub": subject,
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "type": "access",
    })

    assert verify_access_token(token) is None



from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.core.config import settings
from app.security.token_service import (
    create_access_token,
    verify_access_token,
)


def create_custom_token(payload):
    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def test_create_access_token_rejects_zero_user_id():
    with pytest.raises(ValueError, match="Invalid user ID"):
        create_access_token(0)


def test_create_access_token_rejects_negative_user_id():
    with pytest.raises(ValueError, match="Invalid user ID"):
        create_access_token(-1)


def test_verify_token_rejects_wrong_token_type():
    now = datetime.now(timezone.utc)

    token = create_custom_token({
        "sub": "123",
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "type": "refresh",
    })

    assert verify_access_token(token) is None


def test_verify_token_rejects_non_string_subject():
    now = datetime.now(timezone.utc)

    token = create_custom_token({
        "sub": 123,
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "type": "access",
    })

    assert verify_access_token(token) is None


@pytest.mark.parametrize("subject", ["0", "-1"])
def test_verify_token_rejects_non_positive_subject(subject):
    now = datetime.now(timezone.utc)

    token = create_custom_token({
        "sub": subject,
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "type": "access",
    })

    assert verify_access_token(token) is None

