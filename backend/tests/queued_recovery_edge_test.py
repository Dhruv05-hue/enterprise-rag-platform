
import uuid
from unittest.mock import patch

from app.database.models import Document, IngestionJob, User
from app.workers.recovery_dispatcher import recover_queued_jobs


def test_queued_job_without_rq_id_is_skipped(
    test_db_session,
    test_session_factory,
):
    db = test_db_session
    user = None
    document = None

    try:
        unique_id = uuid.uuid4().hex

        user = User(
            email=f"missing-rq-{unique_id}@example.com",
            hashed_password="test-only-hash",
            is_active=True,
        )
        db.add(user)
        db.flush()

        document = Document(
            filename="missing-rq.pdf",
            sha256=uuid.uuid4().hex + uuid.uuid4().hex,
            file_size=100,
            status="queued",
            ownership_type="user",
            owner_user_id=user.id,
            uploaded_by_user_id=user.id,
            access_scope="restricted",
        )
        db.add(document)
        db.flush()

        job = IngestionJob(
            document_id=document.id,
            rq_job_id=None,
            status="queued",
            attempts=0,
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
            ) as mock_inspect,
            patch(
                "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue",
            ) as mock_enqueue,
        ):
            recovered = recover_queued_jobs()

        assert recovered == 0
        mock_inspect.assert_not_called()
        mock_enqueue.assert_not_called()

    finally:
        db.rollback()

        if document is not None:
            db.delete(document)

        if user is not None:
            db.delete(user)

        db.commit()


def test_unknown_rq_status_is_skipped(
    test_db_session,
    test_session_factory,
):
    db = test_db_session
    user = None
    document = None

    try:
        unique_id = uuid.uuid4().hex

        user = User(
            email=f"unknown-rq-{unique_id}@example.com",
            hashed_password="test-only-hash",
            is_active=True,
        )
        db.add(user)
        db.flush()

        document = Document(
            filename="unknown-rq.pdf",
            sha256=uuid.uuid4().hex + uuid.uuid4().hex,
            file_size=100,
            status="queued",
            ownership_type="user",
            owner_user_id=user.id,
            uploaded_by_user_id=user.id,
            access_scope="restricted",
        )
        db.add(document)
        db.flush()

        rq_job_id = f"unknown-{uuid.uuid4().hex}"

        job = IngestionJob(
            document_id=document.id,
            rq_job_id=rq_job_id,
            status="queued",
            attempts=0,
        )
        db.add(job)
        db.commit()

        def inspect_job(candidate_id):
            if candidate_id == rq_job_id:
                return {
                    "exists": True,
                    "status": "unknown-state",
                    "expired": False,
                }

            return {
                "exists": True,
                "status": "queued",
                "expired": False,
            }

        with (
            patch(
                "app.workers.recovery_dispatcher.SessionLocal",
                new=test_session_factory,
            ),
            patch(
                "app.workers.recovery_dispatcher.inspect_rq_job",
                side_effect=inspect_job,
            ),
            patch(
                "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue",
            ) as mock_enqueue,
        ):
            recovered = recover_queued_jobs()

        assert recovered == 0
        mock_enqueue.assert_not_called()

    finally:
        db.rollback()

        if document is not None:
            db.delete(document)

        if user is not None:
            db.delete(user)

        db.commit()


def test_queued_recovery_skips_changed_database_state(
    test_db_session,
    test_session_factory,
):
    db = test_db_session
    user = None
    document = None

    try:
        unique_id = uuid.uuid4().hex

        user = User(
            email=f"changed-state-{unique_id}@example.com",
            hashed_password="test-only-hash",
            is_active=True,
        )
        db.add(user)
        db.flush()

        document = Document(
            filename="changed-state.pdf",
            sha256=uuid.uuid4().hex + uuid.uuid4().hex,
            file_size=100,
            status="queued",
            ownership_type="user",
            owner_user_id=user.id,
            uploaded_by_user_id=user.id,
            access_scope="restricted",
        )
        db.add(document)
        db.flush()

        old_rq_job_id = f"old-{uuid.uuid4().hex}"
        new_rq_job_id = f"new-{uuid.uuid4().hex}"

        job = IngestionJob(
            document_id=document.id,
            rq_job_id=old_rq_job_id,
            status="queued",
            attempts=0,
        )
        db.add(job)
        db.commit()

        # Simulate another process changing the database state
        # after candidate collection but before row-lock revalidation.
        def simulate_database_change(rq_job_id):
            assert rq_job_id == old_rq_job_id

            with test_session_factory() as other_db:
                other_job = other_db.query(IngestionJob).filter(
                    IngestionJob.document_id == document.id
                ).one()

                other_job.rq_job_id = new_rq_job_id
                other_db.commit()

            return {
                "exists": False,
                "status": None,
                "expired": False,
            }

        with (
            patch(
                "app.workers.recovery_dispatcher.SessionLocal",
                new=test_session_factory,
            ),
            patch(
                "app.workers.recovery_dispatcher.inspect_rq_job",
                side_effect=simulate_database_change,
            ),
            patch(
                "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue",
            ) as mock_enqueue,
        ):
            recovered = recover_queued_jobs()

        db.expire_all()

        current_job = db.query(IngestionJob).filter(
            IngestionJob.document_id == document.id
        ).one()

        assert recovered == 0
        assert current_job.rq_job_id == new_rq_job_id
        assert current_job.status == "queued"
        mock_enqueue.assert_not_called()

    finally:
        db.rollback()

        if document is not None:
            db.delete(document)

        if user is not None:
            db.delete(user)

        db.commit()
