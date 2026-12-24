
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.database.models import Document, IngestionJob, User
from app.workers.document_worker import verify_ingestion_attempt


TEST_RQ_JOB_ID = "test-rq-job-identity"


def test_ingestion_attempt_fencing(test_db_session):
    db = test_db_session

    user_id = None
    document_id = None

    try:
        # Create an isolated test user.
        unique_id = uuid.uuid4().hex

        user = User(
            email=f"fencing-test-{unique_id}@example.com",
            hashed_password="test-only-hash",
            is_active=True,
        )
        db.add(user)
        db.flush()
        user_id = user.id

        # Create an isolated test document.
        document = Document(
            filename="attempt-fencing-test.pdf",
            sha256=uuid.uuid4().hex + uuid.uuid4().hex,
            file_size=100,
            status="processing",
            ownership_type="user",
            owner_user_id=user_id,
            organization_id=None,
            uploaded_by_user_id=user_id,
            access_scope="restricted",
        )
        db.add(document)
        db.flush()
        document_id = document.id

        # Create the ingestion job.
        ingestion_job = IngestionJob(
            document_id=document_id,
            rq_job_id=TEST_RQ_JOB_ID,
            status="processing",
            attempts=2,
            error_message=None,
        )
        db.add(ingestion_job)
        db.commit()

        # Test 1: Correct RQ ID + correct attempt.
        with patch(
            "app.workers.document_worker.get_current_job",
            return_value=SimpleNamespace(id=TEST_RQ_JOB_ID),
        ):
            verify_ingestion_attempt(db, document_id, 2)

        # Test 2: Correct RQ ID + incorrect attempt.
        with patch(
            "app.workers.document_worker.get_current_job",
            return_value=SimpleNamespace(id=TEST_RQ_JOB_ID),
        ):
            with pytest.raises(RuntimeError, match="no longer owns"):
                verify_ingestion_attempt(db, document_id, 1)

        # Test 3: Incorrect RQ ID + correct attempt.
        with patch(
            "app.workers.document_worker.get_current_job",
            return_value=SimpleNamespace(id="old-rq-job"),
        ):
            with pytest.raises(RuntimeError, match="no longer owns"):
                verify_ingestion_attempt(db, document_id, 2)

        # Test 4: Correct RQ ID + correct attempt, but queued status.
        ingestion_job.status = "queued"
        db.commit()
        db.refresh(ingestion_job)

        with patch(
            "app.workers.document_worker.get_current_job",
            return_value=SimpleNamespace(id=TEST_RQ_JOB_ID),
        ):
            with pytest.raises(RuntimeError, match="no longer owns"):
                verify_ingestion_attempt(db, document_id, 2)

    finally:
        db.rollback()

        if document_id is not None:
            document = db.get(Document, document_id)
            if document is not None:
                db.delete(document)

        if user_id is not None:
            user = db.get(User, user_id)
            if user is not None:
                db.delete(user)

        db.commit()
