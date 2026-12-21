
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, and_, or_
from sqlalchemy.orm import Session

from app.database.models import DocumentStorageCleanup
from app.ingestion.storage_service import delete_document


MAX_ATTEMPTS = 5
BATCH_SIZE = 10
STALE_PROCESSING_MINUTES = 10


def process_storage_cleanup_jobs(
    db: Session,
    batch_size: int = BATCH_SIZE
) -> dict:

    completed_count = 0
    retry_count = 0
    failed_count = 0

    for _ in range(batch_size):

        now = datetime.now(timezone.utc)

        retry_condition = and_(
            DocumentStorageCleanup.status == "pending",
            or_(
                DocumentStorageCleanup.next_retry_at.is_(None),
                DocumentStorageCleanup.next_retry_at <= now
            )
        )

        stale_condition = and_(
            DocumentStorageCleanup.status == "processing",
            DocumentStorageCleanup.updated_at
            <= now - timedelta(minutes=STALE_PROCESSING_MINUTES)
        )

        # Claim one job safely.
        job = db.scalar(
            select(DocumentStorageCleanup)
            .where(
                or_(
                    retry_condition,
                    stale_condition
                )
            )
            .order_by(DocumentStorageCleanup.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )

        if job is None:
            break

        # Preserve values before committing.
        job_id = job.id
        storage_path = job.storage_path

        # Mark job as processing.
        job.status = "processing"
        job.attempts += 1
        job.last_error = None
        job.next_retry_at = None

        attempt_number = job.attempts

        # Commit the claim before physical file operations.
        db.commit()

        try:
            # Delete the physical PDF.
            # Missing files are treated as successful cleanup.
            delete_document(storage_path)

        except Exception as error:

            # Record the failure and schedule retry.
            job = db.get(DocumentStorageCleanup, job_id)

            if job is None:
                continue

            job.last_error = (
                f"{type(error).__name__}: {error}"
            )[:2000]

            if attempt_number >= MAX_ATTEMPTS:
                job.status = "failed"
                job.next_retry_at = None
                failed_count += 1

            else:
                job.status = "pending"

                retry_delay = min(
                    60 * (2 ** (attempt_number - 1)),
                    3600
                )

                job.next_retry_at = (
                    datetime.now(timezone.utc)
                    + timedelta(seconds=retry_delay)
                )

                retry_count += 1

            db.commit()

        else:

            # Mark successful cleanup.
            job = db.get(DocumentStorageCleanup, job_id)

            if job is None:
                continue

            job.status = "completed"
            job.completed_at = datetime.now(timezone.utc)
            job.last_error = None
            job.next_retry_at = None

            db.commit()

            completed_count += 1

    return {
        "processed": (
            completed_count + retry_count + failed_count
        ),
        "completed": completed_count,
        "scheduled_for_retry": retry_count,
        "permanently_failed": failed_count
    }
