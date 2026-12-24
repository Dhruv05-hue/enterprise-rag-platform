
from unittest.mock import patch

from app.database.session import SessionLocal
from app.database.models import Document, IngestionJob
from app.workers.recovery_dispatcher import recover_queued_jobs


DOCUMENT_ID = 21

original_job = None
original_document_status = None


def prepare_queued_job(rq_job_id):
    """Temporarily prepare Document 21 for queued recovery testing."""

    with SessionLocal() as db:
        job = db.query(IngestionJob).filter(
            IngestionJob.document_id == DOCUMENT_ID
        ).with_for_update().first()

        document = db.query(Document).filter(
            Document.id == DOCUMENT_ID
        ).with_for_update().first()

        if job is None or document is None:
            raise RuntimeError("Test document or ingestion job not found.")

        job.status = "queued"
        job.rq_job_id = rq_job_id
        job.started_at = None
        job.error_message = None

        document.status = "queued"

        db.commit()


try:
    # STEP 1: Save the original database state.
    with SessionLocal() as db:
        job = db.query(IngestionJob).filter(
            IngestionJob.document_id == DOCUMENT_ID
        ).first()

        document = db.query(Document).filter(
            Document.id == DOCUMENT_ID
        ).first()

        if job is None or document is None:
            raise RuntimeError("Test document or ingestion job not found.")

        original_job = {
            "status": job.status,
            "attempts": job.attempts,
            "rq_job_id": job.rq_job_id,
            "started_at": job.started_at,
            "completed_at": job.completed_at,
            "error_message": job.error_message,
        }

        original_document_status = document.status

    print("Original database state saved.")

    # --------------------------------------------------
    # TEST 1: Missing RQ job should be redispatched.
    # --------------------------------------------------

    prepare_queued_job("test-missing-rq-job")

    with (
        patch(
            "app.workers.recovery_dispatcher.inspect_rq_job",
            return_value={
                "exists": False,
                "status": None,
                "expired": False
            }
        ),
        patch(
            "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue"
        ) as mock_enqueue
    ):

        recovered = recover_queued_jobs()

        assert recovered == 1
        mock_enqueue.assert_called_once()

        enqueue_args = mock_enqueue.call_args

        assert enqueue_args.kwargs["job_id"] == "test-missing-rq-job"

    print("PASS: Missing RQ job was redispatched.")

    # --------------------------------------------------
    # TEST 2: Existing queued job should be skipped.
    # --------------------------------------------------

    prepare_queued_job("test-existing-queued-job")

    with (
        patch(
            "app.workers.recovery_dispatcher.inspect_rq_job",
            return_value={
                "exists": True,
                "status": "queued",
                "expired": False
            }
        ),
        patch(
            "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue"
        ) as mock_enqueue
    ):

        recovered = recover_queued_jobs()

        assert recovered == 0
        mock_enqueue.assert_not_called()

    print("PASS: Existing queued RQ job was skipped.")

    # --------------------------------------------------
    # TEST 3: Existing started job should be skipped.
    # --------------------------------------------------

    prepare_queued_job("test-existing-started-job")

    with (
        patch(
            "app.workers.recovery_dispatcher.inspect_rq_job",
            return_value={
                "exists": True,
                "status": "started",
                "expired": False
            }
        ),
        patch(
            "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue"
        ) as mock_enqueue
    ):

        recovered = recover_queued_jobs()

        assert recovered == 0
        mock_enqueue.assert_not_called()

    print("PASS: Existing started RQ job was skipped.")

    # --------------------------------------------------
    # TEST 4: Failed RQ job should not be redispatched.
    # --------------------------------------------------

    prepare_queued_job("test-existing-failed-job")

    with (
        patch(
            "app.workers.recovery_dispatcher.inspect_rq_job",
            return_value={
                "exists": True,
                "status": "failed",
                "expired": False
            }
        ),
        patch(
            "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue"
        ) as mock_enqueue
    ):

        recovered = recover_queued_jobs()

        assert recovered == 0
        mock_enqueue.assert_not_called()

    print("PASS: Failed RQ job was skipped.")

    # --------------------------------------------------
    # TEST 5: Finished RQ job should not be redispatched.
    # --------------------------------------------------

    prepare_queued_job("test-existing-finished-job")

    with (
        patch(
            "app.workers.recovery_dispatcher.inspect_rq_job",
            return_value={
                "exists": True,
                "status": "finished",
                "expired": False
            }
        ),
        patch(
            "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue"
        ) as mock_enqueue
    ):

        recovered = recover_queued_jobs()

        assert recovered == 0
        mock_enqueue.assert_not_called()

    print("PASS: Finished RQ job was skipped.")

    # --------------------------------------------------
    # TEST 6: Redis connection failure should not dispatch.
    # --------------------------------------------------

    prepare_queued_job("test-redis-unavailable")

    with (
        patch(
            "app.workers.recovery_dispatcher.inspect_rq_job",
            side_effect=ConnectionError("Redis unavailable")
        ),
        patch(
            "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue"
        ) as mock_enqueue
    ):

        recovered = recover_queued_jobs()

        assert recovered == 0
        mock_enqueue.assert_not_called()

    print("PASS: Redis connection failure did not trigger dispatch.")

finally:
    # Always restore PostgreSQL state.
    if original_job is not None:

        with SessionLocal() as db:
            job = db.query(IngestionJob).filter(
                IngestionJob.document_id == DOCUMENT_ID
            ).with_for_update().first()

            document = db.query(Document).filter(
                Document.id == DOCUMENT_ID
            ).with_for_update().first()

            if job and document:
                job.status = original_job["status"]
                job.attempts = original_job["attempts"]
                job.rq_job_id = original_job["rq_job_id"]
                job.started_at = original_job["started_at"]
                job.completed_at = original_job["completed_at"]
                job.error_message = original_job["error_message"]

                document.status = original_document_status

                db.commit()

        print("Original PostgreSQL state restored.")
