
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.main import app
from app.database.dependencies import get_db
from app.database.models import (
    User,
    Organization,
    OrganizationMembership,
    AuditLog,
)
from app.database.session import TestSessionLocal
from app.security.password_service import hash_password
from app.security.token_service import create_access_token
from app.security.audit_events import AuditEvents


TEST_PREFIX = "organization-settings-test-"


@pytest.fixture
def organization_settings_api():
    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(
        app,
        client=("127.0.0.1", 12345),
        raise_server_exceptions=False,
    ) as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture
def organization_settings_data():
    db = TestSessionLocal()
    suffix = uuid4().hex

    users = []
    organization = None

    def create_user(label):
        user = User(
            email=f"{TEST_PREFIX}{label}-{suffix}@example.com",
            hashed_password=hash_password("TestPassword123!"),
            is_active=True,
            email_verified=True,
        )
        db.add(user)
        db.flush()
        users.append(user)
        return user

    try:
        owner = create_user("owner")
        admin = create_user("admin")
        member = create_user("member")
        outsider = create_user("outsider")

        organization = Organization(
            name=f"Settings Test Organization {suffix}",
            slug=f"settings-test-{suffix}",
            is_active=True,
        )

        db.add(organization)
        db.flush()

        db.add_all([
            OrganizationMembership(
                user_id=owner.id,
                organization_id=organization.id,
                role="owner",
            ),
            OrganizationMembership(
                user_id=admin.id,
                organization_id=organization.id,
                role="admin",
            ),
            OrganizationMembership(
                user_id=member.id,
                organization_id=organization.id,
                role="member",
            ),
        ])

        db.commit()

        yield {
            "owner_id": owner.id,
            "admin_id": admin.id,
            "member_id": member.id,
            "outsider_id": outsider.id,
            "organization_id": organization.id,
            "original_name": organization.name,
            "original_slug": organization.slug,
        }

    finally:
        db.rollback()

        if organization is not None and organization.id is not None:
            db.execute(
                delete(AuditLog).where(
                    AuditLog.organization_id == organization.id
                )
            )

            db.execute(
                delete(OrganizationMembership).where(
                    OrganizationMembership.organization_id == organization.id
                )
            )

            db.execute(
                delete(Organization).where(
                    Organization.id == organization.id
                )
            )

        user_ids = [user.id for user in users]

        if user_ids:
            db.execute(
                delete(User).where(User.id.in_(user_ids))
            )

        db.commit()
        db.close()


def authenticate(client, user_id):
    token = create_access_token(user_id)
    client.headers.update({
        "Authorization": f"Bearer {token}"
    })


def settings_url(organization_id):
    return f"/api/v1/organizations/{organization_id}/settings"


def test_owner_can_view_organization_settings(
    organization_settings_api,
    organization_settings_data,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data["owner_id"])

    response = client.get(settings_url(data["organization_id"]))

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["id"] == data["organization_id"]
    assert result["name"] == data["original_name"]
    assert result["slug"] == data["original_slug"]
    assert result["is_active"] is True
    assert result["role"] == "owner"


@pytest.mark.parametrize(
    ("role_key", "expected_role"),
    [
        ("admin_id", "admin"),
        ("member_id", "member"),
    ],
)
def test_admin_and_member_can_view_settings(
    organization_settings_api,
    organization_settings_data,
    role_key,
    expected_role,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data[role_key])

    response = client.get(settings_url(data["organization_id"]))

    assert response.status_code == 200, response.text
    assert response.json()["role"] == expected_role


def test_non_member_cannot_view_organization_settings(
    organization_settings_api,
    organization_settings_data,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data["outsider_id"])

    response = client.get(settings_url(data["organization_id"]))

    assert response.status_code == 404


def test_owner_can_update_organization_name(
    organization_settings_api,
    organization_settings_data,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data["owner_id"])

    new_name = "Updated Settings Organization"

    response = client.patch(
        settings_url(data["organization_id"]),
        json={"name": new_name},
    )

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["name"] == new_name
    assert result["slug"] == data["original_slug"]
    assert result["role"] == "owner"


@pytest.mark.parametrize(
    "role_key",
    ["admin_id", "member_id"],
)
def test_admin_and_member_cannot_update_organization_name(
    organization_settings_api,
    organization_settings_data,
    role_key,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data[role_key])

    response = client.patch(
        settings_url(data["organization_id"]),
        json={"name": "Unauthorized Name Change"},
    )

    assert response.status_code == 404


def test_owner_name_update_creates_audit_log(
    organization_settings_api,
    organization_settings_data,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data["owner_id"])

    new_name = "Audited Organization Rename"

    response = client.patch(
        settings_url(data["organization_id"]),
        json={"name": new_name},
    )

    assert response.status_code == 200, response.text

    db = TestSessionLocal()

    try:
        audit_log = db.scalar(
            select(AuditLog).where(
                AuditLog.organization_id == data["organization_id"],
                AuditLog.action == AuditEvents.ORGANIZATION_NAME_UPDATED,
            )
        )

        assert audit_log is not None
        assert audit_log.user_id == data["owner_id"]
        assert audit_log.details["new_name"] == new_name

    finally:
        db.close()


@pytest.mark.parametrize(
    "invalid_name",
    ["", " ", "A"],
)
def test_invalid_organization_name_is_rejected(
    organization_settings_api,
    organization_settings_data,
    invalid_name,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data["owner_id"])

    response = client.patch(
        settings_url(data["organization_id"]),
        json={"name": invalid_name},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "role_key",
    ["admin_id", "member_id"],
)
def test_admin_and_member_cannot_deactivate_organization(
    organization_settings_api,
    organization_settings_data,
    role_key,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data[role_key])

    response = client.delete(
        f"/api/v1/organizations/{data['organization_id']}"
    )

    assert response.status_code == 404


def test_owner_can_deactivate_organization(
    organization_settings_api,
    organization_settings_data,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data["owner_id"])

    response = client.delete(
        f"/api/v1/organizations/{data['organization_id']}"
    )

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["organization_id"] == data["organization_id"]
    assert result["is_active"] is False

    db = TestSessionLocal()

    try:
        organization = db.get(
            Organization,
            data["organization_id"],
        )

        assert organization is not None
        assert organization.is_active is False

    finally:
        db.close()


def test_deactivation_creates_audit_log(
    organization_settings_api,
    organization_settings_data,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data["owner_id"])

    response = client.delete(
        f"/api/v1/organizations/{data['organization_id']}"
    )

    assert response.status_code == 200, response.text

    db = TestSessionLocal()

    try:
        audit_log = db.scalar(
            select(AuditLog).where(
                AuditLog.organization_id == data["organization_id"],
                AuditLog.action == AuditEvents.ORGANIZATION_DEACTIVATED,
            )
        )

        assert audit_log is not None
        assert audit_log.user_id == data["owner_id"]

    finally:
        db.close()


def test_deactivated_organization_settings_are_inaccessible(
    organization_settings_api,
    organization_settings_data,
):
    client = organization_settings_api
    data = organization_settings_data

    authenticate(client, data["owner_id"])

    delete_response = client.delete(
        f"/api/v1/organizations/{data['organization_id']}"
    )

    assert delete_response.status_code == 200, delete_response.text

    settings_response = client.get(
        settings_url(data["organization_id"])
    )

    assert settings_response.status_code == 404


def test_organization_settings_requires_authentication(
    organization_settings_api,
    organization_settings_data,
):
    response = organization_settings_api.get(
        settings_url(organization_settings_data["organization_id"])
    )

    assert response.status_code == 401
