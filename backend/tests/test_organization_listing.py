
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.main import app
from app.database.dependencies import get_db
from app.database.models import (
    User,
    Organization,
    OrganizationMembership,
)
from app.database.session import TestSessionLocal
from app.security.password_service import hash_password
from app.security.token_service import create_access_token


TEST_PREFIX = "organization-list-test-"


@pytest.fixture
def organization_api():
    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture
def organization_data():
    db = TestSessionLocal()
    suffix = uuid4().hex

    users = []
    organizations = []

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
        member = create_user("member")
        outsider = create_user("outsider")

        organization_one = Organization(
            name=f"Organization One {suffix}",
            slug=f"organization-one-{suffix}",
            is_active=True,
        )

        organization_two = Organization(
            name=f"Organization Two {suffix}",
            slug=f"organization-two-{suffix}",
            is_active=True,
        )

        inactive_organization = Organization(
            name=f"Inactive Organization {suffix}",
            slug=f"inactive-organization-{suffix}",
            is_active=False,
        )

        db.add_all([
            organization_one,
            organization_two,
            inactive_organization,
        ])
        db.flush()

        organizations.extend([
            organization_one,
            organization_two,
            inactive_organization,
        ])

        db.add_all([
            OrganizationMembership(
                user_id=owner.id,
                organization_id=organization_one.id,
                role="owner",
            ),
            OrganizationMembership(
                user_id=owner.id,
                organization_id=organization_two.id,
                role="admin",
            ),
            OrganizationMembership(
                user_id=member.id,
                organization_id=organization_one.id,
                role="member",
            ),
            OrganizationMembership(
                user_id=owner.id,
                organization_id=inactive_organization.id,
                role="owner",
            ),
        ])

        db.commit()

        yield {
            "owner_id": owner.id,
            "member_id": member.id,
            "outsider_id": outsider.id,
            "organization_one_id": organization_one.id,
            "organization_two_id": organization_two.id,
        }

    finally:
        db.rollback()

        organization_ids = [
            organization.id for organization in organizations
        ]
        user_ids = [user.id for user in users]

        if organization_ids:
            db.execute(
                delete(OrganizationMembership).where(
                    OrganizationMembership.organization_id.in_(
                        organization_ids
                    )
                )
            )
            db.execute(
                delete(Organization).where(
                    Organization.id.in_(organization_ids)
                )
            )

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


def test_user_sees_only_their_active_organizations(
    organization_api,
    organization_data,
):
    authenticate(organization_api, organization_data["owner_id"])

    response = organization_api.get("/api/v1/organizations/")

    assert response.status_code == 200

    results = response.json()

    assert len(results) == 2

    organization_ids = {item["id"] for item in results}

    assert organization_ids == {
        organization_data["organization_one_id"],
        organization_data["organization_two_id"],
    }


def test_organization_list_includes_correct_membership_roles(
    organization_api,
    organization_data,
):
    authenticate(organization_api, organization_data["owner_id"])

    response = organization_api.get("/api/v1/organizations/")

    assert response.status_code == 200

    roles = {
        item["id"]: item["role"]
        for item in response.json()
    }

    assert roles[organization_data["organization_one_id"]] == "owner"
    assert roles[organization_data["organization_two_id"]] == "admin"


def test_member_sees_organization_with_member_role(
    organization_api,
    organization_data,
):
    authenticate(organization_api, organization_data["member_id"])

    response = organization_api.get("/api/v1/organizations/")

    assert response.status_code == 200

    results = response.json()

    assert len(results) == 1
    assert results[0]["id"] == organization_data["organization_one_id"]
    assert results[0]["role"] == "member"


def test_user_without_memberships_gets_empty_list(
    organization_api,
    organization_data,
):
    authenticate(organization_api, organization_data["outsider_id"])

    response = organization_api.get("/api/v1/organizations/")

    assert response.status_code == 200
    assert response.json() == []


def test_organization_list_requires_authentication(
    organization_api,
):
    response = organization_api.get("/api/v1/organizations/")

    assert response.status_code == 401
