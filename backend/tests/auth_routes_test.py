
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.main import app
from app.api.dependencies import get_db as auth_get_db
from app.database.dependencies import get_db
from app.database.models import AuditLog, User
from app.database.session import TestSessionLocal
from app.core.rate_limiter import limiter
from app.security.audit_events import AuditEvents
from app.security.password_service import hash_password
from app.security.token_service import create_access_token


TEST_CLIENT_IP = "198.51.100.10"
TEST_EMAIL_PREFIX = "auth-test-"
TEST_PASSWORD = "StrongPassword123!"


@pytest.fixture
def auth_client(monkeypatch):
    """
    API test client using only the isolated test database.

    Does not enter the application lifespan.
    Does not connect to development Redis DB 0.
    """

    # Disable rate limiting for this test fixture only.
    # Restore the original setting automatically after the test.
    monkeypatch.setattr(limiter, "enabled", False)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    # Both the route and get_current_user use this dependency.
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[auth_get_db] = override_get_db

    client = TestClient(
        app,
        client=(TEST_CLIENT_IP, 50000),
        raise_server_exceptions=False,
    )

    try:
        yield client

    finally:
        client.close()

        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(auth_get_db, None)

        # Routes commit their transactions, so explicitly clean
        # committed audit records and test users.
        cleanup_db = TestSessionLocal()

        try:
            cleanup_db.execute(
                delete(AuditLog).where(
                    AuditLog.ip_address == TEST_CLIENT_IP
                )
            )

            cleanup_db.execute(
                delete(User).where(
                    User.email.like(f"{TEST_EMAIL_PREFIX}%")
                )
            )

            cleanup_db.commit()

        finally:
            cleanup_db.close()


def unique_email():
    return f"{TEST_EMAIL_PREFIX}{uuid4().hex}@example.com"


def create_test_user(
    email: str | None = None,
    password: str = TEST_PASSWORD,
    is_active: bool = True,
):
    """
    Create a user directly in enterprise_rag_test.
    """

    db = TestSessionLocal()

    try:
        user = User(
            email=email or unique_email(),
            hashed_password=hash_password(password),
            is_active=is_active,
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        return user.id, user.email

    finally:
        db.close()


def get_audit_events(ip_address=TEST_CLIENT_IP):
    db = TestSessionLocal()

    try:
        return db.scalars(
            select(AuditLog).where(
                AuditLog.ip_address == ip_address
            )
        ).all()

    finally:
        db.close()


# ============================================================
# REGISTRATION TESTS
# ============================================================

def test_register_user_success(auth_client):

    email = unique_email()

    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["email"] == email
    assert data["is_active"] is True
    assert "id" in data
    assert "hashed_password" not in data

    events = get_audit_events()

    assert any(
        event.action == AuditEvents.USER_REGISTERED
        and event.resource_type == "user"
        for event in events
    )


def test_register_normalizes_email(auth_client):

    email = unique_email()
    mixed_case_email = email.upper()

    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": mixed_case_email,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == email


def test_register_duplicate_email_returns_409(auth_client):

    email = unique_email()

    first_response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert first_response.status_code == 201

    second_response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert second_response.status_code == 409
    assert second_response.json()["detail"] == (
        "An account with this email already exists."
    )


def test_register_invalid_email_returns_422(auth_client):

    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "invalid-email",
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 422


def test_register_short_password_returns_422(auth_client):

    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": unique_email(),
            "password": "short",
        },
    )

    assert response.status_code == 422


def test_register_audit_failure_rolls_back_user(
    auth_client,
    monkeypatch,
):
    from app.api.routes import auth as auth_routes

    email = unique_email()

    def fail_audit(*args, **kwargs):
        raise RuntimeError("Simulated audit failure")

    monkeypatch.setattr(
        auth_routes,
        "log_audit_event",
        fail_audit,
    )

    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 500

    db = TestSessionLocal()

    try:
        user = db.scalar(
            select(User).where(User.email == email)
        )

        assert user is None

    finally:
        db.close()


# ============================================================
# LOGIN TESTS
# ============================================================

def test_login_success(auth_client):

    user_id, email = create_test_user()

    response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["token_type"] == "bearer"
    assert isinstance(data["access_token"], str)
    assert len(data["access_token"]) > 0

    events = get_audit_events()

    assert any(
        event.user_id == user_id
        and event.action == AuditEvents.LOGIN_SUCCESS
        for event in events
    )


def test_login_normalizes_email(auth_client):

    user_id, email = create_test_user()

    response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email.upper(),
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 200


def test_login_unknown_user_returns_401(auth_client):

    response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": unique_email(),
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Incorrect email or password."
    )

    events = get_audit_events()

    assert any(
        event.action == AuditEvents.LOGIN_FAILED
        and event.user_id is None
        for event in events
    )


def test_login_wrong_password_returns_401(auth_client):

    user_id, email = create_test_user()

    response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401

    events = get_audit_events()

    assert any(
        event.user_id == user_id
        and event.action == AuditEvents.LOGIN_FAILED
        for event in events
    )


def test_login_inactive_user_returns_403(auth_client):

    user_id, email = create_test_user(
        is_active=False
    )

    response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "User account is inactive."
    )

    events = get_audit_events()

    assert any(
        event.user_id == user_id
        and event.action == AuditEvents.LOGIN_BLOCKED
        for event in events
    )


# ============================================================
# PROFILE TESTS
# ============================================================

def test_get_me_authenticated_user(auth_client):

    user_id, email = create_test_user()

    token = create_access_token(user_id)

    response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == user_id
    assert data["email"] == email
    assert data["is_active"] is True
    assert "hashed_password" not in data


def test_get_me_without_token_returns_401(auth_client):

    response = auth_client.get(
        "/api/v1/auth/me"
    )

    assert response.status_code == 401


def test_get_me_invalid_token_returns_401(auth_client):

    response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": "Bearer invalid.token.value"
        },
    )

    assert response.status_code == 401


def test_get_me_expired_token_returns_401(auth_client):

    user_id, _ = create_test_user()

    expired_token = create_access_token(
        user_id,
        expires_delta=timedelta(seconds=-1),
    )

    response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {expired_token}"
        },
    )

    assert response.status_code == 401


def test_get_me_nonexistent_user_returns_401(auth_client):

    token = create_access_token(999999999)

    response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 401


def test_get_me_inactive_user_returns_403(auth_client):

    user_id, _ = create_test_user(
        is_active=False
    )

    token = create_access_token(user_id)

    response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "User account is inactive."
    )




def test_register_integrity_error_returns_409(
    auth_client,
    monkeypatch,
):
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session

    def fail_flush(self, *args, **kwargs):
        raise IntegrityError(
            "INSERT INTO users",
            {},
            Exception("Simulated unique constraint violation"),
        )

    monkeypatch.setattr(Session, "flush", fail_flush)

    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": unique_email(),
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "An account with this email already exists."
    )
