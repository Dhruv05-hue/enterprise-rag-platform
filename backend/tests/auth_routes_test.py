
from datetime import timedelta
from uuid import uuid4
from app.database.models import AuthOTP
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
from app.security.password_service import hash_password, verify_password
from app.security.token_service import create_access_token


TEST_CLIENT_IP = "198.51.100.10"
TEST_EMAIL_PREFIX = "auth-test-"
TEST_PASSWORD = "StrongPassword123!"
NEW_TEST_PASSWORD = "NewStrongPassword456!"


# ============================================================
# FIXTURES
# ============================================================

@pytest.fixture
def sent_otps():
    """Capture OTP emails without sending real emails."""
    return []


@pytest.fixture
def auth_client(monkeypatch, sent_otps):
    """
    API test client using only the isolated test database.

    Does not enter the application lifespan.
    Does not connect to development Redis DB 0.
    """

    from app.api.routes import auth as auth_routes

    monkeypatch.setattr(limiter, "enabled", False)

    def mock_send_otp_email(to_email, otp, purpose):
        sent_otps.append({
            "to_email": to_email,
            "otp": otp,
            "purpose": purpose,
        })

    monkeypatch.setattr(
        auth_routes,
        "send_otp_email",
        mock_send_otp_email,
    )

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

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


# ============================================================
# TEST HELPERS
# ============================================================

def unique_email():
    return f"{TEST_EMAIL_PREFIX}{uuid4().hex}@example.com"


def create_test_user(
    email: str | None = None,
    password: str = TEST_PASSWORD,
    is_active: bool = True,
    email_verified: bool = True,
):
    """Create a user directly in enterprise_rag_test."""

    db = TestSessionLocal()

    try:
        user = User(
            email=email or unique_email(),
            hashed_password=hash_password(password),
            is_active=is_active,
            email_verified=email_verified,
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

def test_register_user_success(auth_client, sent_otps):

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
    assert data["email_verified"] is False
    assert "id" in data
    assert "hashed_password" not in data

    assert len(sent_otps) == 1
    assert sent_otps[0]["to_email"] == email
    assert sent_otps[0]["purpose"] == "email_verification"
    assert len(sent_otps[0]["otp"]) == 6

    events = get_audit_events()

    assert any(
        event.action == AuditEvents.USER_REGISTERED
        and event.resource_type == "user"
        for event in events
    )


def test_register_email_delivery_failure_invalidates_otp(
    auth_client,
    monkeypatch,
):
    from app.api.routes import auth as auth_routes
    from app.ingestion.email_service import EmailDeliveryError

    email = unique_email()

    def fail_email_delivery(*args, **kwargs):
        raise EmailDeliveryError("Simulated Brevo failure")

    monkeypatch.setattr(
        auth_routes,
        "send_otp_email",
        fail_email_delivery,
    )

    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 503

    response_data = response.json()

    assert "Simulated Brevo failure" not in str(response_data)
    assert "api_key" not in str(response_data).lower()

    db = TestSessionLocal()

    try:
        user = db.scalar(
            select(User).where(User.email == email)
        )

        assert user is not None
        assert user.email_verified is False

        otp_record = db.scalar(
            select(AuthOTP).where(
                AuthOTP.user_id == user.id,
                AuthOTP.purpose == "email_verification",
            )
        )

        assert otp_record is not None
        assert otp_record.consumed_at is not None

    finally:
        db.close()




def test_register_normalizes_email(auth_client):

    email = unique_email()

    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": email.upper(),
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



def test_resend_verification_email_delivery_failure_invalidates_otp(
    auth_client,
    monkeypatch,
):
    from app.api.routes import auth as auth_routes
    from app.ingestion.email_service import EmailDeliveryError

    user_id, email = create_test_user(email_verified=False)

    def fail_email_delivery(*args, **kwargs):
        raise EmailDeliveryError("Simulated Brevo failure")

    monkeypatch.setattr(
        auth_routes,
        "send_otp_email",
        fail_email_delivery,
    )

    response = auth_client.post(
        "/api/v1/auth/resend-verification",
        json={"email": email},
    )

    assert response.status_code == 503
    assert "Simulated Brevo failure" not in str(response.json())
    assert "api_key" not in str(response.json()).lower()

    db = TestSessionLocal()

    try:
        otp_record = db.scalar(
            select(AuthOTP).where(
                AuthOTP.user_id == user_id,
                AuthOTP.purpose == "email_verification",
            ).order_by(AuthOTP.created_at.desc())
        )

        assert otp_record is not None
        assert otp_record.consumed_at is not None

    finally:
        db.close()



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
        is_active=False,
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


def test_login_unverified_user_returns_403(auth_client):

    user_id, email = create_test_user(
        email_verified=False,
    )

    response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 403

    detail = response.json()["detail"]

    assert detail["code"] == "EMAIL_NOT_VERIFIED"

    events = get_audit_events()

    assert any(
        event.user_id == user_id
        and event.action == AuditEvents.LOGIN_BLOCKED
        and event.details.get("reason") == "email_not_verified"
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
    assert data["email_verified"] is True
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
        is_active=False,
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


# ============================================================
# EMAIL VERIFICATION INTEGRATION TEST
# ============================================================

def test_complete_registration_email_verification_and_login(
    auth_client,
    sent_otps,
):
    email = unique_email()

    # 1. Register a new account.
    register_response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert register_response.status_code == 201
    assert register_response.json()["email_verified"] is False

    # 2. Confirm verification email was generated.
    assert len(sent_otps) == 1

    verification_email = sent_otps[0]

    assert verification_email["to_email"] == email
    assert verification_email["purpose"] == "email_verification"

    otp = verification_email["otp"]

    # 3. Verify the email.
    verification_response = auth_client.post(
        "/api/v1/auth/verify-email",
        json={
            "email": email,
            "otp": otp,
        },
    )

    assert verification_response.status_code == 200

    # 4. Confirm the database reflects verification.
    db = TestSessionLocal()

    try:
        user = db.scalar(
            select(User).where(User.email == email)
        )

        assert user is not None
        assert user.email_verified is True

    finally:
        db.close()

    # 5. Confirm the verified user can log in.
    login_response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": TEST_PASSWORD,
        },
    )

    assert login_response.status_code == 200
    assert login_response.json()["token_type"] == "bearer"
    assert login_response.json()["access_token"]


# ============================================================
# PASSWORD RESET INTEGRATION TEST
# ============================================================


def test_complete_forgot_password_reset_and_login(
    auth_client,
    sent_otps,
):
    # 1. Create an existing verified user.
    user_id, email = create_test_user()

    # 2. Log in before password reset.
    old_login_response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": TEST_PASSWORD,
        },
    )

    assert old_login_response.status_code == 200

    old_token = old_login_response.json()["access_token"]

    # Confirm the original token works.
    old_profile_response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {old_token}"
        },
    )

    assert old_profile_response.status_code == 200

    # 3. Request password reset.
    forgot_response = auth_client.post(
        "/api/v1/auth/forgot-password",
        json={
            "email": email,
        },
    )

    assert forgot_response.status_code == 200

    # 4. Confirm password-reset email was generated.
    assert len(sent_otps) == 1

    reset_email = sent_otps[0]

    assert reset_email["to_email"] == email
    assert reset_email["purpose"] == "password_reset"

    otp = reset_email["otp"]

    # 5. Reset the password.
    reset_response = auth_client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": email,
            "otp": otp,
            "new_password": NEW_TEST_PASSWORD,
        },
    )

    assert reset_response.status_code == 200

    # 6. Verify the password and token version in the database.
    db = TestSessionLocal()

    try:
        user = db.scalar(
            select(User).where(User.id == user_id)
        )

        assert user is not None

        assert verify_password(
            NEW_TEST_PASSWORD,
            user.hashed_password,
        )

        assert not verify_password(
            TEST_PASSWORD,
            user.hashed_password,
        )

        assert user.token_version == 1

    finally:
        db.close()

    # 7. The old access token must now be rejected.
    revoked_token_response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {old_token}"
        },
    )

    assert revoked_token_response.status_code == 401

    # 8. Log in using the new password.
    new_login_response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": NEW_TEST_PASSWORD,
        },
    )

    assert new_login_response.status_code == 200

    new_token = new_login_response.json()["access_token"]

    # 9. The newly issued token must work.
    new_profile_response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {new_token}"
        },
    )

    assert new_profile_response.status_code == 200
    assert new_profile_response.json()["id"] == user_id



def test_forgot_password_email_delivery_failure_invalidates_otp(
    auth_client,
    monkeypatch,
):
    from app.api.routes import auth as auth_routes
    from app.ingestion.email_service import EmailDeliveryError

    user_id, email = create_test_user()

    def fail_email_delivery(*args, **kwargs):
        raise EmailDeliveryError("Simulated Brevo failure")

    monkeypatch.setattr(
        auth_routes,
        "send_otp_email",
        fail_email_delivery,
    )

    response = auth_client.post(
        "/api/v1/auth/forgot-password",
        json={"email": email},
    )

    assert response.status_code == 503
    assert "Simulated Brevo failure" not in str(response.json())
    assert "api_key" not in str(response.json()).lower()

    db = TestSessionLocal()

    try:
        otp_record = db.scalar(
            select(AuthOTP).where(
                AuthOTP.user_id == user_id,
                AuthOTP.purpose == "password_reset",
            ).order_by(AuthOTP.created_at.desc())
        )

        assert otp_record is not None
        assert otp_record.consumed_at is not None

    finally:
        db.close()



from datetime import timedelta
from uuid import uuid4
from app.database.models import AuthOTP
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
from app.security.password_service import hash_password, verify_password
from app.security.token_service import create_access_token


TEST_CLIENT_IP = "198.51.100.10"
TEST_EMAIL_PREFIX = "auth-test-"
TEST_PASSWORD = "StrongPassword123!"
NEW_TEST_PASSWORD = "NewStrongPassword456!"


# ============================================================
# FIXTURES
# ============================================================

@pytest.fixture
def sent_otps():
    """Capture OTP emails without sending real emails."""
    return []


@pytest.fixture
def auth_client(monkeypatch, sent_otps):
    """
    API test client using only the isolated test database.

    Does not enter the application lifespan.
    Does not connect to development Redis DB 0.
    """

    from app.api.routes import auth as auth_routes

    monkeypatch.setattr(limiter, "enabled", False)

    def mock_send_otp_email(to_email, otp, purpose):
        sent_otps.append({
            "to_email": to_email,
            "otp": otp,
            "purpose": purpose,
        })

    monkeypatch.setattr(
        auth_routes,
        "send_otp_email",
        mock_send_otp_email,
    )

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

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


# ============================================================
# TEST HELPERS
# ============================================================

def unique_email():
    return f"{TEST_EMAIL_PREFIX}{uuid4().hex}@example.com"


def create_test_user(
    email: str | None = None,
    password: str = TEST_PASSWORD,
    is_active: bool = True,
    email_verified: bool = True,
):
    """Create a user directly in enterprise_rag_test."""

    db = TestSessionLocal()

    try:
        user = User(
            email=email or unique_email(),
            hashed_password=hash_password(password),
            is_active=is_active,
            email_verified=email_verified,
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

def test_register_user_success(auth_client, sent_otps):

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
    assert data["email_verified"] is False
    assert "id" in data
    assert "hashed_password" not in data

    assert len(sent_otps) == 1
    assert sent_otps[0]["to_email"] == email
    assert sent_otps[0]["purpose"] == "email_verification"
    assert len(sent_otps[0]["otp"]) == 6

    events = get_audit_events()

    assert any(
        event.action == AuditEvents.USER_REGISTERED
        and event.resource_type == "user"
        for event in events
    )


def test_register_email_delivery_failure_invalidates_otp(
    auth_client,
    monkeypatch,
):
    from app.api.routes import auth as auth_routes
    from app.ingestion.email_service import EmailDeliveryError

    email = unique_email()

    def fail_email_delivery(*args, **kwargs):
        raise EmailDeliveryError("Simulated Brevo failure")

    monkeypatch.setattr(
        auth_routes,
        "send_otp_email",
        fail_email_delivery,
    )

    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 503

    response_data = response.json()

    assert "Simulated Brevo failure" not in str(response_data)
    assert "api_key" not in str(response_data).lower()

    db = TestSessionLocal()

    try:
        user = db.scalar(
            select(User).where(User.email == email)
        )

        assert user is not None
        assert user.email_verified is False

        otp_record = db.scalar(
            select(AuthOTP).where(
                AuthOTP.user_id == user.id,
                AuthOTP.purpose == "email_verification",
            )
        )

        assert otp_record is not None
        assert otp_record.consumed_at is not None

    finally:
        db.close()




def test_register_normalizes_email(auth_client):

    email = unique_email()

    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": email.upper(),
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



def test_resend_verification_email_delivery_failure_invalidates_otp(
    auth_client,
    monkeypatch,
):
    from app.api.routes import auth as auth_routes
    from app.ingestion.email_service import EmailDeliveryError

    user_id, email = create_test_user(email_verified=False)

    def fail_email_delivery(*args, **kwargs):
        raise EmailDeliveryError("Simulated Brevo failure")

    monkeypatch.setattr(
        auth_routes,
        "send_otp_email",
        fail_email_delivery,
    )

    response = auth_client.post(
        "/api/v1/auth/resend-verification",
        json={"email": email},
    )

    assert response.status_code == 503
    assert "Simulated Brevo failure" not in str(response.json())
    assert "api_key" not in str(response.json()).lower()

    db = TestSessionLocal()

    try:
        otp_record = db.scalar(
            select(AuthOTP).where(
                AuthOTP.user_id == user_id,
                AuthOTP.purpose == "email_verification",
            ).order_by(AuthOTP.created_at.desc())
        )

        assert otp_record is not None
        assert otp_record.consumed_at is not None

    finally:
        db.close()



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
        is_active=False,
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


def test_login_unverified_user_returns_403(auth_client):

    user_id, email = create_test_user(
        email_verified=False,
    )

    response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 403

    detail = response.json()["detail"]

    assert detail["code"] == "EMAIL_NOT_VERIFIED"

    events = get_audit_events()

    assert any(
        event.user_id == user_id
        and event.action == AuditEvents.LOGIN_BLOCKED
        and event.details.get("reason") == "email_not_verified"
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
    assert data["email_verified"] is True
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
        is_active=False,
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


# ============================================================
# EMAIL VERIFICATION INTEGRATION TEST
# ============================================================

def test_complete_registration_email_verification_and_login(
    auth_client,
    sent_otps,
):
    email = unique_email()

    # 1. Register a new account.
    register_response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert register_response.status_code == 201
    assert register_response.json()["email_verified"] is False

    # 2. Confirm verification email was generated.
    assert len(sent_otps) == 1

    verification_email = sent_otps[0]

    assert verification_email["to_email"] == email
    assert verification_email["purpose"] == "email_verification"

    otp = verification_email["otp"]

    # 3. Verify the email.
    verification_response = auth_client.post(
        "/api/v1/auth/verify-email",
        json={
            "email": email,
            "otp": otp,
        },
    )

    assert verification_response.status_code == 200

    # 4. Confirm the database reflects verification.
    db = TestSessionLocal()

    try:
        user = db.scalar(
            select(User).where(User.email == email)
        )

        assert user is not None
        assert user.email_verified is True

    finally:
        db.close()

    # 5. Confirm the verified user can log in.
    login_response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": TEST_PASSWORD,
        },
    )

    assert login_response.status_code == 200
    assert login_response.json()["token_type"] == "bearer"
    assert login_response.json()["access_token"]


# ============================================================
# PASSWORD RESET INTEGRATION TEST
# ============================================================


def test_complete_forgot_password_reset_and_login(
    auth_client,
    sent_otps,
):
    # 1. Create an existing verified user.
    user_id, email = create_test_user()

    # 2. Log in before password reset.
    old_login_response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": TEST_PASSWORD,
        },
    )

    assert old_login_response.status_code == 200

    old_token = old_login_response.json()["access_token"]

    # Confirm the original token works.
    old_profile_response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {old_token}"
        },
    )

    assert old_profile_response.status_code == 200

    # 3. Request password reset.
    forgot_response = auth_client.post(
        "/api/v1/auth/forgot-password",
        json={
            "email": email,
        },
    )

    assert forgot_response.status_code == 200

    # 4. Confirm password-reset email was generated.
    assert len(sent_otps) == 1

    reset_email = sent_otps[0]

    assert reset_email["to_email"] == email
    assert reset_email["purpose"] == "password_reset"

    otp = reset_email["otp"]

    # 5. Reset the password.
    reset_response = auth_client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": email,
            "otp": otp,
            "new_password": NEW_TEST_PASSWORD,
        },
    )

    assert reset_response.status_code == 200

    # 6. Verify the password and token version in the database.
    db = TestSessionLocal()

    try:
        user = db.scalar(
            select(User).where(User.id == user_id)
        )

        assert user is not None

        assert verify_password(
            NEW_TEST_PASSWORD,
            user.hashed_password,
        )

        assert not verify_password(
            TEST_PASSWORD,
            user.hashed_password,
        )

        assert user.token_version == 1

    finally:
        db.close()

    # 7. The old access token must now be rejected.
    revoked_token_response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {old_token}"
        },
    )

    assert revoked_token_response.status_code == 401

    # 8. Log in using the new password.
    new_login_response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": NEW_TEST_PASSWORD,
        },
    )

    assert new_login_response.status_code == 200

    new_token = new_login_response.json()["access_token"]

    # 9. The newly issued token must work.
    new_profile_response = auth_client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {new_token}"
        },
    )

    assert new_profile_response.status_code == 200
    assert new_profile_response.json()["id"] == user_id



def test_forgot_password_email_delivery_failure_invalidates_otp(
    auth_client,
    monkeypatch,
):
    from app.api.routes import auth as auth_routes
    from app.ingestion.email_service import EmailDeliveryError

    user_id, email = create_test_user()

    def fail_email_delivery(*args, **kwargs):
        raise EmailDeliveryError("Simulated Brevo failure")

    monkeypatch.setattr(
        auth_routes,
        "send_otp_email",
        fail_email_delivery,
    )

    response = auth_client.post(
        "/api/v1/auth/forgot-password",
        json={"email": email},
    )

    assert response.status_code == 503
    assert "Simulated Brevo failure" not in str(response.json())
    assert "api_key" not in str(response.json()).lower()

    db = TestSessionLocal()

    try:
        otp_record = db.scalar(
            select(AuthOTP).where(
                AuthOTP.user_id == user_id,
                AuthOTP.purpose == "password_reset",
            ).order_by(AuthOTP.created_at.desc())
        )

        assert otp_record is not None
        assert otp_record.consumed_at is not None

    finally:
        db.close()




# ============================================================
# LOGOUT TESTS
# ============================================================

def test_logout_clears_authentication_and_csrf_cookies(auth_client):
    # 1. Create a verified user.
    _, email = create_test_user()

    # 2. Log in to establish the authentication and CSRF cookies.
    login_response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": TEST_PASSWORD,
        },
    )

    assert login_response.status_code == 200
    assert auth_client.cookies.get("access_token") is not None
    assert auth_client.cookies.get("csrf_token") is not None

    # 3. Send logout with the required CSRF protection.
    csrf_token = auth_client.cookies.get("csrf_token")

    logout_response = auth_client.post(
        "/api/v1/auth/logout",
        headers={
            "Origin": "http://localhost:5173",
            "X-CSRF-Token": csrf_token,
        },
    )

    assert logout_response.status_code == 200
    assert logout_response.json()["message"] == "Logged out successfully."

    # 4. Verify both cookies have been cleared.
    assert auth_client.cookies.get("access_token") is None
    assert auth_client.cookies.get("csrf_token") is None

    # 5. Confirm cookie-based authentication no longer works.
    profile_response = auth_client.get("/api/v1/auth/me")

    assert profile_response.status_code == 401


def test_logout_without_csrf_token_returns_403(auth_client):
    # Create a verified user and log in.
    _, email = create_test_user()

    login_response = auth_client.post(
        "/api/v1/auth/login",
        data={
            "username": email,
            "password": TEST_PASSWORD,
        },
    )

    assert login_response.status_code == 200

    # Attempt logout without the CSRF header.
    response = auth_client.post(
        "/api/v1/auth/logout",
        headers={
            "Origin": "http://localhost:5173",
        },
    )

    assert response.status_code == 403
