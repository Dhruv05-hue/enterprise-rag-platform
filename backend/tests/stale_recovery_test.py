
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch


from app.database.models import Document, IngestionJob, User
from app.workers.recovery_dispatcher import recover_stale_processing_jobs


def test_stale_processing_job_recovery(
    test_db_session,
    test_session_factory,
):
    db = test_db_session

    user_id = None
    document_id = None

    old_rq_job_id = f"stale-test-{uuid.uuid4().hex}"

    try:
        # Create an isolated test user.
        unique_id = uuid.uuid4().hex

        user = User(
            email=f"stale-recovery-{unique_id}@example.com",
            hashed_password="test-only-hash",
            is_active=True,
        )
        db.add(user)
        db.flush()
        user_id = user.id

        # Create a document in processing state.
        document = Document(
            filename="stale-recovery-test.pdf",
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

        original_attempts = 2

        # Create a stale ingestion job.
        ingestion_job = IngestionJob(
            document_id=document_id,
            rq_job_id=old_rq_job_id,
            status="processing",
            attempts=original_attempts,
            started_at=datetime.now(timezone.utc) - timedelta(minutes=36),
            error_message=None,
        )
        db.add(ingestion_job)
        db.commit()

        # Isolate Redis inspection to this test job.
        def fake_inspect_rq_job(rq_job_id):
            if rq_job_id == old_rq_job_id:
                return {
                    "exists": False,
                    "status": None,
                    "expired": False,
                }

            # Avoid recovering unrelated active jobs.
            return {
                "exists": True,
                "status": "started",
                "expired": False,
            }

        # Use only the isolated test database.
        with (
            patch(
                "app.workers.recovery_dispatcher.SessionLocal",
                new=test_session_factory,
            ),
            patch(
                "app.workers.recovery_dispatcher.inspect_rq_job",
                side_effect=fake_inspect_rq_job,
            ),
            patch(
                "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue",
            ) as mock_enqueue,
        ):

            recovered = recover_stale_processing_jobs()

        # Verify the recovered database state.
        db.expire_all()

        recovered_job = db.query(IngestionJob).filter(
            IngestionJob.document_id == document_id
        ).one()

        recovered_document = db.get(Document, document_id)

        assert recovered == 1

        assert recovered_job.status == "queued"
        assert recovered_document.status == "queued"

        # Recovery must not increment worker attempts.
        assert recovered_job.attempts == original_attempts

        # Recovery must assign a new RQ identity.
        assert recovered_job.rq_job_id != old_rq_job_id
        assert recovered_job.rq_job_id is not None

        # Verify the new job was dispatched.
        mock_enqueue.assert_called_once()

        enqueue_args = mock_enqueue.call_args

        assert enqueue_args.kwargs["job_id"] == recovered_job.rq_job_id
        assert enqueue_args.args[1] == document_id

        # The old RQ identity must not be dispatched again.
        assert enqueue_args.kwargs["job_id"] != old_rq_job_id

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


def test_active_rq_job_is_not_recovered(
    test_db_session,
    test_session_factory,
):
    db = test_db_session

    user_id = None
    document_id = None
    rq_job_id = f"active-test-{uuid.uuid4().hex}"

    try:
        unique_id = uuid.uuid4().hex

        user = User(
            email=f"active-recovery-{unique_id}@example.com",
            hashed_password="test-only-hash",
            is_active=True,
        )
        db.add(user)
        db.flush()
        user_id = user.id

        document = Document(
            filename="active-recovery-test.pdf",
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

        job = IngestionJob(
            document_id=document_id,
            rq_job_id=rq_job_id,
            status="processing",
            attempts=1,
            started_at=datetime.now(timezone.utc) - timedelta(minutes=36),
        )
        db.add(job)
        db.commit()

        with (
            patch(
                "app.workers.recovery_dispatcher.SessionLocal",
                new=test_session_factory,
            ),
            patch(
                "app.workers.recovery_dispatcher.inspect_rq_job",
                return_value={
                    "exists": True,
                    "status": "started",
                    "expired": False,
                },
            ),
            patch(
                "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue"
            ) as mock_enqueue,
        ):
            recovered = recover_stale_processing_jobs()

        db.expire_all()

        current_job = db.query(IngestionJob).filter(
            IngestionJob.document_id == document_id
        ).one()

        assert recovered == 0
        assert current_job.status == "processing"
        assert current_job.rq_job_id == rq_job_id
        assert current_job.attempts == 1
        mock_enqueue.assert_not_called()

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