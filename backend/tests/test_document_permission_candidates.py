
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
    Document,
)
from app.database.session import TestSessionLocal
from app.security.password_service import hash_password
from app.security.token_service import create_access_token


TEST_PREFIX = "permission-candidate-test-"


@pytest.fixture
def candidate_api():
    """API client isolated from the development database."""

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
def test_data():
    """Create isolated users, documents, and organizations."""

    db = TestSessionLocal()

    suffix = uuid4().hex

    users = []
    organizations = []
    documents = []

    def create_user(label, is_active=True):
        user = User(
            email=f"{TEST_PREFIX}{label}-{suffix}@example.com",
            hashed_password=hash_password("TestPassword123!"),
            is_active=is_active,
            email_verified=True,
        )
        db.add(user)
        db.flush()
        users.append(user)
        return user

    try:
        owner = create_user("owner")
        recipient = create_user("recipient")
        outsider = create_user("outsider")
        inactive = create_user("inactive", is_active=False)

        personal_document = Document(
            filename="personal-test.pdf",
            sha256=uuid4().hex + uuid4().hex,
            file_size=100,
            ownership_type="user",
            access_scope="restricted",
            owner_user_id=owner.id,
            uploaded_by_user_id=owner.id,
        )
        db.add(personal_document)
        db.flush()
        documents.append(personal_document)

        organization = Organization(
            name=f"Candidate Test Organization {suffix}",
            slug=f"candidate-test-{suffix}",
            is_active=True,
        )
        db.add(organization)
        db.flush()
        organizations.append(organization)

        db.add_all([
            OrganizationMembership(
                user_id=owner.id,
                organization_id=organization.id,
                role="owner",
            ),
            OrganizationMembership(
                user_id=recipient.id,
                organization_id=organization.id,
                role="member",
            ),
        ])

        organization_document = Document(
            filename="organization-test.pdf",
            sha256=uuid4().hex + uuid4().hex,
            file_size=100,
            ownership_type="organization",
            access_scope="restricted",
            organization_id=organization.id,
            uploaded_by_user_id=owner.id,
        )
        db.add(organization_document)
        db.flush()
        documents.append(organization_document)

        db.commit()

        yield {
            "owner_id": owner.id,
            "owner_email": owner.email,
            "recipient_id": recipient.id,
            "recipient_email": recipient.email,
            "outsider_email": outsider.email,
            "inactive_email": inactive.email,
            "personal_document_id": personal_document.id,
            "organization_document_id": organization_document.id,
            "organization_id": organization.id,
        }

    finally:
        db.rollback()

        document_ids = [item.id for item in documents]
        organization_ids = [item.id for item in organizations]
        user_ids = [item.id for item in users]

        if document_ids:
            db.execute(
                delete(Document).where(Document.id.in_(document_ids))
            )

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


def authenticated_client(client, user_id):
    token = create_access_token(user_id)
    client.headers.update({
        "Authorization": f"Bearer {token}"
    })


def test_personal_document_candidate_lookup_success(
    candidate_api,
    test_data,
):
    authenticated_client(candidate_api, test_data["owner_id"])

    response = candidate_api.get(
        f"/api/v1/documents/{test_data['personal_document_id']}"
        "/permission-candidates",
        params={
            "email": f"  {test_data['recipient_email'].upper()}  "
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": test_data["recipient_id"],
        "email": test_data["recipient_email"],
    }


def test_candidate_lookup_rejects_inactive_user(
    candidate_api,
    test_data,
):
    authenticated_client(candidate_api, test_data["owner_id"])

    response = candidate_api.get(
        f"/api/v1/documents/{test_data['personal_document_id']}"
        "/permission-candidates",
        params={"email": test_data["inactive_email"]},
    )

    assert response.status_code == 404


def test_candidate_lookup_rejects_self_sharing(
    candidate_api,
    test_data,
):
    authenticated_client(candidate_api, test_data["owner_id"])

    response = candidate_api.get(
        f"/api/v1/documents/{test_data['personal_document_id']}"
        "/permission-candidates",
        params={"email": test_data["owner_email"]},
    )

    assert response.status_code == 404


def test_candidate_lookup_rejects_unauthorized_user(
    candidate_api,
    test_data,
):
    # The outsider does not own or manage this personal document.
    db = TestSessionLocal()
    try:
        outsider = db.query(User).filter(
            User.email == test_data["outsider_email"]
        ).one()
        outsider_id = outsider.id
    finally:
        db.close()

    authenticated_client(candidate_api, outsider_id)

    response = candidate_api.get(
        f"/api/v1/documents/{test_data['personal_document_id']}"
        "/permission-candidates",
        params={"email": test_data["recipient_email"]},
    )

    assert response.status_code == 404


def test_organization_candidate_lookup_success(
    candidate_api,
    test_data,
):
    authenticated_client(candidate_api, test_data["owner_id"])

    response = candidate_api.get(
        f"/api/v1/documents/{test_data['organization_document_id']}"
        "/permission-candidates",
        params={"email": test_data["recipient_email"]},
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": test_data["recipient_id"],
        "email": test_data["recipient_email"],
    }


def test_organization_candidate_rejects_non_member(
    candidate_api,
    test_data,
):
    authenticated_client(candidate_api, test_data["owner_id"])

    response = candidate_api.get(
        f"/api/v1/documents/{test_data['organization_document_id']}"
        "/permission-candidates",
        params={"email": test_data["outsider_email"]},
    )

    assert response.status_code == 404


def test_candidate_lookup_rejects_empty_email(
    candidate_api,
    test_data,
):
    authenticated_client(candidate_api, test_data["owner_id"])

    response = candidate_api.get(
        f"/api/v1/documents/{test_data['personal_document_id']}"
        "/permission-candidates",
        params={"email": "   "},
    )

    assert response.status_code == 422


def test_candidate_lookup_requires_authentication(
    candidate_api,
    test_data,
):
    response = candidate_api.get(
        f"/api/v1/documents/{test_data['personal_document_id']}"
        "/permission-candidates",
        params={"email": test_data["recipient_email"]},
    )

    assert response.status_code == 401
