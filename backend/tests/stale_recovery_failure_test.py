
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from sqlalchemy.orm import Query
from app.database.models import Document, IngestionJob, User
from app.workers.recovery_dispatcher import recover_stale_processing_jobs


def create_stale_records(db):
    unique_id = uuid.uuid4().hex

    user = User(
        email=f"stale-failure-{unique_id}@example.com",
        hashed_password="test-only-hash",
        is_active=True,
    )
    db.add(user)
    db.flush()

    document = Document(
        filename="stale-failure.pdf",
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

    job = IngestionJob(
        document_id=document.id,
        rq_job_id=f"stale-failure-{uuid.uuid4().hex}",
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


def test_enqueue_failure_keeps_job_queued(
    test_db_session,
    test_session_factory,
):
    db = test_db_session
    user = document = None

    try:
        user, document, job = create_stale_records(db)
        old_rq_job_id = job.rq_job_id

        with (
            patch(
                "app.workers.recovery_dispatcher.SessionLocal",
                new=test_session_factory,
            ),
            patch(
                "app.workers.recovery_dispatcher.inspect_rq_job",
                return_value={
                    "exists": False,
                    "status": None,
                    "expired": False,
                },
            ),
            patch(
                "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue",
                side_effect=RuntimeError("Simulated Redis failure"),
            ) as mock_enqueue,
        ):
            recovered = recover_stale_processing_jobs()

        db.expire_all()

        current_job = db.query(IngestionJob).filter(
            IngestionJob.document_id == document.id
        ).one()

        current_document = db.get(Document, document.id)

        assert recovered == 0
        assert current_job.status == "queued"
        assert current_job.rq_job_id != old_rq_job_id
        assert current_job.attempts == 2
        assert current_job.started_at is None
        assert current_document.status == "queued"
        mock_enqueue.assert_called_once()

    finally:
        cleanup_records(db, document, user)


def test_missing_document_is_not_enqueued(
    test_db_session,
    test_session_factory,
):
    db = test_db_session
    user = document = None

    try:
        user, document, job = create_stale_records(db)

        original_first = Query.first

        def controlled_first(query, *args, **kwargs):
            entity = query.column_descriptions[0].get("entity")

            if entity is Document:
                return None

            return original_first(query, *args, **kwargs)

        with (
            patch(
                "app.workers.recovery_dispatcher.SessionLocal",
                new=test_session_factory,
            ),
            patch(
                "app.workers.recovery_dispatcher.inspect_rq_job",
                return_value={
                    "exists": False,
                    "status": None,
                    "expired": False,
                },
            ),
            patch.object(
                Query,
                "first",
                new=controlled_first,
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

        assert recovered == 0
        assert current_job.status == "processing"
        assert current_document.status == "processing"
        mock_enqueue.assert_not_called()

    finally:
        cleanup_records(db, document, user)

