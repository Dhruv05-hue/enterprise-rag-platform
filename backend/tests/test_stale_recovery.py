
from datetime import datetime, timedelta, timezone

from app.database.session import SessionLocal
from app.database.models import Document, IngestionJob
from app.core.queue import queue_redis_connection
from app.workers.recovery_dispatcher import recover_stale_processing_jobs
from rq.job import Job
from rq.exceptions import NoSuchJobError


DOCUMENT_ID = 21

original_job = None
original_document_status = None
new_rq_job_id = None

try:
    # Save original state and simulate a stale processing job.
    with SessionLocal() as db:
        job = db.query(IngestionJob).filter(
            IngestionJob.document_id == DOCUMENT_ID
        ).with_for_update().first()

        document = db.query(Document).filter(
            Document.id == DOCUMENT_ID
        ).with_for_update().first()

        if job is None or document is None:
            raise RuntimeError("Test document or ingestion job not found.")

        if job.status != "completed":
            raise RuntimeError("Document 21 is not in completed state.")

        original_job = {
            "status": job.status,
            "attempts": job.attempts,
            "rq_job_id": job.rq_job_id,
            "started_at": job.started_at,
            "error_message": job.error_message,
        }

        original_document_status = document.status

        job.status = "processing"
        job.started_at = datetime.now(timezone.utc) - timedelta(minutes=36)
        document.status = "processing"

        db.commit()

    print("Temporary stale state created.")

    # Run the actual recovery function.
    recovered = recover_stale_processing_jobs()
    print("Recovered jobs:", recovered)

    # Verify the recovery result.
    # Verify the recovery result.
    with SessionLocal() as db:
        job = db.query(IngestionJob).filter(
            IngestionJob.document_id == DOCUMENT_ID
        ).first()

        document = db.query(Document).filter(
            Document.id == DOCUMENT_ID
        ).first()

        if job is None or document is None:
            raise RuntimeError("Recovered job or document not found.")

        new_rq_job_id = job.rq_job_id

        print("Recovered status:", job.status)
        print("Recovered document status:", document.status)
        print("Recovered attempts:", job.attempts)
        print("New RQ ID:", new_rq_job_id)

        assert recovered == 1
        assert job.status == "queued"
        assert document.status == "queued"

        # Recovery must not increment the worker attempt counter.
        assert job.attempts == original_job["attempts"]

        # Recovery must replace the previous RQ identity.
        assert new_rq_job_id != original_job["rq_job_id"]

    print("PASS: Stale job was recovered.")
    print("PASS: Document status was reset to queued.")
    print("PASS: Attempts counter remained unchanged.")
    print("PASS: New RQ job ID was assigned.")

finally:
    # STEP 1: Attempt Redis cleanup.
    if new_rq_job_id:
        try:
            rq_job = Job.fetch(
                new_rq_job_id,
                connection=queue_redis_connection
            )
            rq_job.delete(remove_from_queue=True)
            print("Temporary RQ job removed.")

        except NoSuchJobError:
            print("Temporary RQ job was not found in Redis.")

        except Exception as exc:
            print(f"Redis cleanup failed: {exc}")

    # STEP 2: Always attempt PostgreSQL restoration,
    # regardless of Redis cleanup outcome.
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
                job.error_message = original_job["error_message"]

                document.status = original_document_status

                db.commit()
                print("Original PostgreSQL state restored.")