
import hashlib
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.main import app
from app.database.dependencies import get_db
from app.database.session import TestSessionLocal
from app.database.models import (
    User,
    Organization,
    OrganizationMembership,
    Document,
    IngestionJob,
    AuditLog,
)
from app.core.rate_limiter import limiter
from app.security.password_service import hash_password
from app.security.token_service import create_access_token
from app.ingestion.organization_service import create_organization

from app.api.routes import organization_documents


TEST_PREFIX = "org-doc-test-"
VALID_PDF = b"%PDF-1.4\nTest PDF content"


@pytest.fixture
def organization_documents_api(monkeypatch):
    monkeypatch.setattr(limiter, "enabled", False)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    client = TestClient(
    app,
    raise_server_exceptions=False,
    client=("127.0.0.1", 50000),
    )

    yield client

    client.close()
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def organization_documents_data():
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

        organization_one = create_organization(
            db=db,
            name=f"Organization One {suffix}",
            creator_user_id=owner.id,
        )

        organization_two = create_organization(
            db=db,
            name=f"Organization Two {suffix}",
            creator_user_id=owner.id,
        )

        organizations.extend([
            organization_one,
            organization_two,
        ])

        db.add(
            OrganizationMembership(
                user_id=member.id,
                organization_id=organization_one.id,
                role="member",
            )
        )

        db.commit()

        yield {
            "owner_id": owner.id,
            "member_id": member.id,
            "outsider_id": outsider.id,
            "organization_one_id": organization_one.id,
            "organization_two_id": organization_two.id,
        }

    finally:
        organization_ids = [
            organization.id for organization in organizations
        ]
        user_ids = [user.id for user in users]

        if organization_ids:
            document_ids = db.scalars(
                select(Document.id).where(
                    Document.organization_id.in_(organization_ids)
                )
            ).all()

            if document_ids:
                db.execute(
                    delete(IngestionJob).where(
                        IngestionJob.document_id.in_(document_ids)
                    )
                )

                db.execute(
                    delete(Document).where(
                        Document.id.in_(document_ids)
                    )
                )

            db.execute(
                delete(AuditLog).where(
                    AuditLog.organization_id.in_(organization_ids)
                )
            )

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


@pytest.fixture
def mock_document_upload_dependencies(monkeypatch):
    """
    Prevent tests from writing physical files or dispatching
    real Redis/RQ jobs.
    """

    monkeypatch.setattr(
        "app.ingestion.document_service.save_document",
        lambda file_bytes: f"mock-storage/{uuid4().hex}.pdf",
    )

    monkeypatch.setattr(
        organization_documents,
        "delete_document",
        MagicMock(),
    )

    def mock_enqueue(*args, **kwargs):
        return SimpleNamespace(id=kwargs["job_id"])

    enqueue_mock = MagicMock(side_effect=mock_enqueue)

    monkeypatch.setattr(
        organization_documents.document_ingestion_queue,
        "enqueue",
        enqueue_mock,
    )

    return enqueue_mock


def authenticate(client, user_id):
    token = create_access_token(user_id)

    client.headers.update({
        "Authorization": f"Bearer {token}"
    })


def upload_pdf(client, organization_id, filename="test.pdf", content=VALID_PDF):
    return client.post(
        f"/api/v1/organizations/{organization_id}/documents/upload",
        files={
            "file": (
                filename,
                content,
                "application/pdf",
            )
        },
    )


def test_organization_document_upload_success(
    organization_documents_api,
    organization_documents_data,
    mock_document_upload_dependencies,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["owner_id"])

    response = upload_pdf(
        client,
        data["organization_one_id"],
    )

    assert response.status_code == 202

    result = response.json()

    assert result["organization_id"] == data["organization_one_id"]
    assert result["filename"] == "test.pdf"
    assert result["status"] == "queued"
    assert result["queue_status"] == "dispatched"
    assert result["document_id"] is not None
    assert result["ingestion_job_id"] is not None
    assert result["rq_job_id"] is not None

    mock_document_upload_dependencies.assert_called_once()


def test_upload_creates_correct_organization_document_and_job(
    organization_documents_api,
    organization_documents_data,
    mock_document_upload_dependencies,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["owner_id"])

    response = upload_pdf(
        client,
        data["organization_one_id"],
    )

    assert response.status_code == 202

    document_id = response.json()["document_id"]

    db = TestSessionLocal()

    try:
        document = db.get(Document, document_id)

        assert document is not None
        assert document.ownership_type == "organization"
        assert document.organization_id == data["organization_one_id"]
        assert document.owner_user_id is None
        assert document.uploaded_by_user_id == data["owner_id"]
        assert document.access_scope == "organization"
        assert document.status == "queued"
        assert document.sha256 == hashlib.sha256(VALID_PDF).hexdigest()

        ingestion_job = db.scalar(
            select(IngestionJob).where(
                IngestionJob.document_id == document_id
            )
        )

        assert ingestion_job is not None
        assert ingestion_job.status == "queued"
        assert ingestion_job.attempts == 0
        assert ingestion_job.rq_job_id == response.json()["rq_job_id"]

    finally:
        db.close()


def test_organization_member_can_upload_document(
    organization_documents_api,
    organization_documents_data,
    mock_document_upload_dependencies,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["member_id"])

    response = upload_pdf(
        client,
        data["organization_one_id"],
    )

    assert response.status_code == 202
    assert response.json()["queue_status"] == "dispatched"


def test_non_member_cannot_upload_document(
    organization_documents_api,
    organization_documents_data,
    mock_document_upload_dependencies,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["outsider_id"])

    response = upload_pdf(
        client,
        data["organization_one_id"],
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Organization not found or access denied."
    )

    mock_document_upload_dependencies.assert_not_called()


def test_upload_requires_authentication(
    organization_documents_api,
    organization_documents_data,
):
    response = upload_pdf(
        organization_documents_api,
        organization_documents_data["organization_one_id"],
    )

    assert response.status_code == 401


def test_upload_rejects_non_pdf_filename(
    organization_documents_api,
    organization_documents_data,
    mock_document_upload_dependencies,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["owner_id"])

    response = upload_pdf(
        client,
        data["organization_one_id"],
        filename="notes.txt",
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Only PDF files are supported."

    mock_document_upload_dependencies.assert_not_called()


def test_upload_rejects_invalid_pdf_signature(
    organization_documents_api,
    organization_documents_data,
    mock_document_upload_dependencies,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["owner_id"])

    response = upload_pdf(
        client,
        data["organization_one_id"],
        content=b"This is not a PDF",
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid PDF file."

    mock_document_upload_dependencies.assert_not_called()


def test_duplicate_document_upload_returns_conflict(
    organization_documents_api,
    organization_documents_data,
    mock_document_upload_dependencies,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["owner_id"])

    first_response = upload_pdf(
        client,
        data["organization_one_id"],
        filename="first.pdf",
    )

    second_response = upload_pdf(
        client,
        data["organization_one_id"],
        filename="duplicate.pdf",
    )

    assert first_response.status_code == 202
    assert second_response.status_code == 409
    assert second_response.json()["detail"] == (
        "This document has already been uploaded to this organization."
    )


def test_same_document_can_be_uploaded_to_different_organizations(
    organization_documents_api,
    organization_documents_data,
    mock_document_upload_dependencies,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["owner_id"])

    first_response = upload_pdf(
        client,
        data["organization_one_id"],
    )

    second_response = upload_pdf(
        client,
        data["organization_two_id"],
    )

    assert first_response.status_code == 202
    assert second_response.status_code == 202

    assert (
        first_response.json()["document_id"]
        != second_response.json()["document_id"]
    )


def test_redis_dispatch_failure_keeps_document_queued(
    organization_documents_api,
    organization_documents_data,
    monkeypatch,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["owner_id"])

    monkeypatch.setattr(
        "app.ingestion.document_service.save_document",
        lambda file_bytes: f"mock-storage/{uuid4().hex}.pdf",
    )

    monkeypatch.setattr(
        organization_documents.document_ingestion_queue,
        "enqueue",
        MagicMock(side_effect=RuntimeError("Redis unavailable")),
    )

    response = upload_pdf(
        client,
        data["organization_one_id"],
    )

    assert response.status_code == 202

    result = response.json()

    assert result["status"] == "queued"
    assert result["queue_status"] == "pending_dispatch"

    db = TestSessionLocal()

    try:
        document = db.get(Document, result["document_id"])

        assert document is not None
        assert document.status == "queued"

        ingestion_job = db.scalar(
            select(IngestionJob).where(
                IngestionJob.document_id == document.id
            )
        )

        assert ingestion_job is not None
        assert ingestion_job.status == "queued"

    finally:
        db.close()


def test_member_can_list_organization_documents(
    organization_documents_api,
    organization_documents_data,
    mock_document_upload_dependencies,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["owner_id"])

    upload_response = upload_pdf(
        client,
        data["organization_one_id"],
    )

    assert upload_response.status_code == 202

    authenticate(client, data["member_id"])

    response = client.get(
        f"/api/v1/organizations/{data['organization_one_id']}/documents"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["organization_id"] == data["organization_one_id"]
    assert result["total_documents"] == 1
    assert result["documents"][0]["filename"] == "test.pdf"


def test_non_member_cannot_list_organization_documents(
    organization_documents_api,
    organization_documents_data,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["outsider_id"])

    response = client.get(
        f"/api/v1/organizations/{data['organization_one_id']}/documents"
    )

    assert response.status_code == 404


def test_listing_returns_only_requested_organization_documents(
    organization_documents_api,
    organization_documents_data,
    mock_document_upload_dependencies,
):
    client = organization_documents_api
    data = organization_documents_data

    authenticate(client, data["owner_id"])

    first_response = upload_pdf(
        client,
        data["organization_one_id"],
        filename="organization-one.pdf",
        content=b"%PDF-1.4\nOrganization One",
    )

    second_response = upload_pdf(
        client,
        data["organization_two_id"],
        filename="organization-two.pdf",
        content=b"%PDF-1.4\nOrganization Two",
    )

    assert first_response.status_code == 202
    assert second_response.status_code == 202

    response = client.get(
        f"/api/v1/organizations/{data['organization_one_id']}/documents"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total_documents"] == 1
    assert result["documents"][0]["filename"] == "organization-one.pdf"
