
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import HTTPException, Request

from app.api.dependencies import get_current_user
from app.core.config import settings


def create_request(cookie_token: str | None = None) -> Request:
    headers = []

    if cookie_token:
        headers.append(
            (
                b"cookie",
                f"{settings.auth_cookie_name}={cookie_token}".encode(),
            )
        )

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": headers,
        "query_string": b"",
        "scheme": "http",
        "server": ("testserver", 80),
        "client": ("testclient", 12345),
    }

    return Request(scope)


def test_get_current_user_returns_active_user():
    user = SimpleNamespace(
        id=10,
        is_active=True,
        token_version=0,
    )

    db = SimpleNamespace(
        get=lambda model, user_id: user
    )

    with patch(
        "app.api.dependencies.verify_access_token_with_version",
        return_value=(10, 0),
    ) as mock_verify:
        result = get_current_user(
            request=create_request(),
            token="valid-token",
            db=db,
        )

    assert result is user
    mock_verify.assert_called_once_with("valid-token")


def test_get_current_user_rejects_invalid_token():
    db = SimpleNamespace()

    with patch(
        "app.api.dependencies.verify_access_token_with_version",
        return_value=None,
    ):
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(
                request=create_request(),
                token="invalid-token",
                db=db,
            )

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Could not validate credentials."
    assert exc_info.value.headers == {
        "WWW-Authenticate": "Bearer"
    }


def test_get_current_user_rejects_missing_user():
    db = SimpleNamespace(
        get=lambda model, user_id: None
    )

    with patch(
        "app.api.dependencies.verify_access_token_with_version",
        return_value=(999, 0),
    ):
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(
                request=create_request(),
                token="valid-token",
                db=db,
            )

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Could not validate credentials."


def test_get_current_user_rejects_inactive_user():
    user = SimpleNamespace(
        id=10,
        is_active=False,
        token_version=0,
    )

    db = SimpleNamespace(
        get=lambda model, user_id: user
    )

    with patch(
        "app.api.dependencies.verify_access_token_with_version",
        return_value=(10, 0),
    ):
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(
                request=create_request(),
                token="valid-token",
                db=db,
            )

    assert exc_info.value.status_code == 403
    assert exc_info.value.detail == "User account is inactive."


def test_get_current_user_rejects_outdated_token_version():
    user = SimpleNamespace(
        id=10,
        is_active=True,
        token_version=1,
    )

    db = SimpleNamespace(
        get=lambda model, user_id: user
    )

    with patch(
        "app.api.dependencies.verify_access_token_with_version",
        return_value=(10, 0),
    ):
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(
                request=create_request(),
                token="old-token",
                db=db,
            )

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Could not validate credentials."


def test_get_current_user_accepts_current_token_version():
    user = SimpleNamespace(
        id=10,
        is_active=True,
        token_version=2,
    )

    db = SimpleNamespace(
        get=lambda model, user_id: user
    )

    with patch(
        "app.api.dependencies.verify_access_token_with_version",
        return_value=(10, 2),
    ):
        result = get_current_user(
            request=create_request(),
            token="current-token",
            db=db,
        )

    assert result is user


def test_get_current_user_authenticates_with_cookie():
    user = SimpleNamespace(
        id=10,
        is_active=True,
        token_version=0,
    )

    db = SimpleNamespace(
        get=lambda model, user_id: user
    )

    with patch(
        "app.api.dependencies.verify_access_token_with_version",
        return_value=(10, 0),
    ) as mock_verify:
        result = get_current_user(
            request=create_request(cookie_token="cookie-token"),
            token=None,
            db=db,
        )

    assert result is user
    mock_verify.assert_called_once_with("cookie-token")
