
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.database.models import Document, IngestionJob, User
from app.workers.recovery_dispatcher import recover_stale_processing_jobs


def create_stale_records(db, suffix):
    unique_id = uuid.uuid4().hex

    user = User(
        email=f"stale-edge-{unique_id}@example.com",
        hashed_password="test-only-hash",
        is_active=True,
    )
    db.add(user)
    db.flush()

    document = Document(
        filename=f"{suffix}.pdf",
        sha256=uuid.uuid4().hex + uuid.uuid4().hex,
        file_size=100,
        status="processing",
        ownership_type="user",
        owner_user_id=user.id,
        uploaded_by_user_id=user.id,
        access_scope="restricted",
    )
    db.add(document)
    db.flush()

    rq_job_id = f"stale-edge-{uuid.uuid4().hex}"

    job = IngestionJob(
        document_id=document.id,
        rq_job_id=rq_job_id,
        status="processing",
        attempts=2,
        started_at=datetime.now(timezone.utc) - timedelta(minutes=36),
    )
    db.add(job)
    db.commit()

    return user, document, job


def cleanup_records(db, document, user):
    db.rollback()

    if document is not None:
        db.delete(document)

    if user is not None:
        db.delete(user)

    db.commit()


def test_expired_rq_execution_is_recovered(
    test_db_session,
    test_session_factory,
):
    db = test_db_session
    user = document = None

    try:
        user, document, job = create_stale_records(
            db, "expired-execution"
        )

        old_rq_job_id = job.rq_job_id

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
                    "expired": True,
                },
            ),
            patch(
                "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue",
            ) as mock_enqueue,
        ):
            recovered = recover_stale_processing_jobs()

        db.expire_all()

        current_job = db.query(IngestionJob).filter(
            IngestionJob.document_id == document.id
        ).one()

        current_document = db.get(Document, document.id)

        assert recovered == 1
        assert current_job.status == "queued"
        assert current_job.rq_job_id != old_rq_job_id
        assert current_job.attempts == 2
        assert current_document.status == "queued"
        mock_enqueue.assert_called_once()

    finally:
        cleanup_records(db, document, user)


def test_waiting_rq_states_are_not_recovered(
    test_db_session,
    test_session_factory,
):
    db = test_db_session
    user = document = None

    try:
        user, document, job = create_stale_records(
            db, "waiting-execution"
        )

        rq_job_id = job.rq_job_id

        for status in ("queued", "deferred", "scheduled"):
            with (
                patch(
                    "app.workers.recovery_dispatcher.SessionLocal",
                    new=test_session_factory,
                ),
                patch(
                    "app.workers.recovery_dispatcher.inspect_rq_job",
                    return_value={
                        "exists": True,
                        "status": status,
                        "expired": False,
                    },
                ),
                patch(
                    "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue",
                ) as mock_enqueue,
            ):
                recovered = recover_stale_processing_jobs()

            assert recovered == 0
            mock_enqueue.assert_not_called()

            # Database record must remain unchanged.
            db.expire_all()

            current_job = db.query(IngestionJob).filter(
                IngestionJob.document_id == document.id
            ).one()

            assert current_job.status == "processing"
            assert current_job.rq_job_id == rq_job_id

    finally:
        cleanup_records(db, document, user)


def test_stale_recovery_skips_changed_database_state(
    test_db_session,
    test_session_factory,
):
    db = test_db_session
    user = document = None

    try:
        user, document, job = create_stale_records(
            db, "changed-stale-state"
        )

        old_rq_job_id = job.rq_job_id
        new_rq_job_id = f"new-{uuid.uuid4().hex}"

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
            recovered = recover_stale_processing_jobs()

        db.expire_all()

        current_job = db.query(IngestionJob).filter(
            IngestionJob.document_id == document.id
        ).one()

        assert recovered == 0
        assert current_job.status == "processing"
        assert current_job.rq_job_id == new_rq_job_id
        mock_enqueue.assert_not_called()

    finally:
        cleanup_records(db, document, user)
