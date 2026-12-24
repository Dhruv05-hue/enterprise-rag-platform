from uuid import uuid4
import logging
from rq.registry import (
    StartedJobRegistry,
    FailedJobRegistry,
    FinishedJobRegistry
)
from rq.job import Job
from rq.exceptions import NoSuchJobError
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from app.database.models import Document
from app.database.session import SessionLocal
from app.database.models import IngestionJob

from app.core.queue import (
    document_ingestion_queue,
    queue_redis_connection
)

from app.workers.document_worker import (
    process_document,
    mark_document_ingestion_failed
)

from rq import Retry


logger = logging.getLogger(__name__)




def recover_queued_jobs():
    """
    Find queued ingestion jobs in PostgreSQL
    and redispatch jobs missing from Redis.

    Redis inspection happens outside PostgreSQL sessions.
    PostgreSQL remains the source of truth.
    """

    recovered_count = 0

    # STEP 1: Collect queued job candidates from PostgreSQL.
    with SessionLocal() as db:

        queued_jobs = db.query(
            IngestionJob.id,
            IngestionJob.document_id,
            IngestionJob.rq_job_id
        ).filter(
            IngestionJob.status == "queued"
        ).all()

    # The database session is now closed.

    # STEP 2: Inspect each candidate in Redis.
    for candidate in queued_jobs:

        ingestion_job_id = candidate.id
        document_id = candidate.document_id
        rq_job_id = candidate.rq_job_id

        if not rq_job_id:
            logger.warning(
                "Queued ingestion job has no RQ job ID "
                "| ingestion_job_id=%s",
                ingestion_job_id
            )
            continue

        try:

            rq_state = inspect_rq_job(rq_job_id)

            # STEP 3: Handle existing RQ jobs.

            if rq_state["exists"]:

                status = rq_state["status"]

                if status in (
                    "queued",
                    "started",
                    "deferred",
                    "scheduled"
                ):
                    logger.info(
                        "Skipping queued recovery; RQ job already exists "
                        "| rq_job_id=%s | status=%s",
                        rq_job_id,
                        status
                    )
                    continue

                if status == "failed":
                    logger.warning(
                        "RQ job is failed; manual or separate failure "
                        "reconciliation is required "
                        "| ingestion_job_id=%s | rq_job_id=%s",
                        ingestion_job_id,
                        rq_job_id
                    )
                    continue

                if status == "finished":
                    logger.warning(
                        "RQ job finished but PostgreSQL still says queued; "
                        "reconciliation is required "
                        "| ingestion_job_id=%s | rq_job_id=%s",
                        ingestion_job_id,
                        rq_job_id
                    )
                    continue

                logger.warning(
                    "RQ job has an unrecognized state; skipping recovery "
                    "| ingestion_job_id=%s | rq_job_id=%s | status=%s",
                    ingestion_job_id,
                    rq_job_id,
                    status
                )
                continue

            # STEP 4: RQ job is missing.
            # Lock and revalidate the PostgreSQL record.

            with SessionLocal() as db:

                ingestion_job = db.query(IngestionJob).filter(
                    IngestionJob.id == ingestion_job_id
                ).with_for_update().first()

                if ingestion_job is None:
                    continue

                # Confirm the job is still queued and has
                # the same RQ identity as our candidate.
                if (
                    ingestion_job.status != "queued"
                    or ingestion_job.rq_job_id != rq_job_id
                ):
                    logger.info(
                        "Skipping redispatch because database state changed "
                        "| ingestion_job_id=%s",
                        ingestion_job_id
                    )
                    continue

            # STEP 5: Redispatch after closing the database session.
            try:

                document_ingestion_queue.enqueue(
                    process_document,
                    document_id,
                    job_id=rq_job_id,
                    retry=Retry(
                        max=3,
                        interval=[10, 30, 60]
                    ),
                    on_failure=mark_document_ingestion_failed,
                    job_timeout=1800
                )

                recovered_count += 1

                logger.info(
                    "Queued ingestion job recovered "
                    "| document_id=%s | rq_job_id=%s",
                    document_id,
                    rq_job_id
                )

            except Exception:
                logger.exception(
                    "Failed to redispatch queued ingestion job "
                    "| document_id=%s | rq_job_id=%s",
                    document_id,
                    rq_job_id
                )

        except Exception:
            # Includes Redis connection errors.
            # Never treat Redis unavailability as a missing job.
            logger.exception(
                "Queued job inspection failed "
                "| ingestion_job_id=%s | rq_job_id=%s",
                ingestion_job_id,
                rq_job_id
            )

    return recovered_count


def find_stale_processing_jobs():
    """
    Find ingestion jobs that have remained in processing
    for longer than the configured stale threshold.

    This function only identifies candidates.
    It does not modify PostgreSQL or Redis.
    """

    stale_threshold = datetime.now(timezone.utc) - timedelta(
        minutes=35
    )

    with SessionLocal() as db:

        stale_jobs = db.query(IngestionJob).filter(
            IngestionJob.status == "processing",
            IngestionJob.started_at < stale_threshold
        ).all()

        logger.info(
            "Stale processing candidates found | count=%s",
            len(stale_jobs)
        )

        return [
            {
                "ingestion_job_id": job.id,
                "document_id": job.document_id,
                "rq_job_id": job.rq_job_id,
                "started_at": job.started_at,
                "attempts": job.attempts
            }
            for job in stale_jobs
        ]



def is_rq_execution_expired(rq_job_id: str) -> bool:
    """
    Check whether an RQ job has an expired Started registry entry.

    Returns True only when the job ID is found among expired
    Started entries.
    """

    started_registry = StartedJobRegistry(
        queue=document_ingestion_queue,
        connection=queue_redis_connection
    )

    expired_job_ids = started_registry.get_expired_job_ids()

    if rq_job_id in expired_job_ids:
        logger.warning(
            "RQ execution expired | rq_job_id=%s",
            rq_job_id
        )
        return True

    return False


def inspect_rq_job(rq_job_id: str) -> dict:
    """
    Inspect the RQ job record and Started registry.

    Does not modify Redis or PostgreSQL.
    """

    started_registry = StartedJobRegistry(
        queue=document_ingestion_queue,
        connection=queue_redis_connection
    )

    expired_job_ids = started_registry.get_expired_job_ids()

    try:
        rq_job = Job.fetch(
            rq_job_id,
            connection=queue_redis_connection
        )

        status = rq_job.get_status()

        return {
            "exists": True,
            "status": status.value,
            "expired": rq_job_id in expired_job_ids
        }

    except NoSuchJobError:
        return {
            "exists": False,
            "status": None,
            "expired": rq_job_id in expired_job_ids
        }


def get_rq_registry_state(rq_job_id: str) -> dict:
    """
    Check whether an RQ job appears in Started,
    Failed, or Finished registries.
    """

    started = StartedJobRegistry(
        queue=document_ingestion_queue,
        connection=queue_redis_connection
    )

    failed = FailedJobRegistry(
        queue=document_ingestion_queue,
        connection=queue_redis_connection
    )

    finished = FinishedJobRegistry(
        queue=document_ingestion_queue,
        connection=queue_redis_connection
    )

    return {
        "started": rq_job_id in started.get_job_ids(),
        "expired": rq_job_id in started.get_expired_job_ids(),
        "failed": rq_job_id in failed.get_job_ids(),
        "finished": rq_job_id in finished.get_job_ids()
    }


def recover_stale_processing_jobs():
    """
    Recover stale ingestion jobs whose RQ execution
    is no longer active.

    Redis inspection happens outside PostgreSQL row locks.
    PostgreSQL remains the source of truth.
    """

    recovered_count = 0

    stale_threshold = datetime.now(timezone.utc) - timedelta(
        minutes=35
    )

    # STEP 1: Collect stale job candidates from PostgreSQL.
    with SessionLocal() as db:

        stale_jobs = db.query(
            IngestionJob.id,
            IngestionJob.document_id,
            IngestionJob.rq_job_id,
            IngestionJob.started_at
        ).filter(
            IngestionJob.status == "processing",
            IngestionJob.started_at < stale_threshold
        ).all()

    # STEP 2: Inspect Redis without holding database locks.
    for candidate in stale_jobs:

        job_id = candidate.id
        document_id = candidate.document_id
        old_rq_job_id = candidate.rq_job_id
        candidate_started_at = candidate.started_at

        try:

            rq_state = (
                inspect_rq_job(old_rq_job_id)
                if old_rq_job_id
                else {
                    "exists": False,
                    "status": None,
                    "expired": False
                }
            )

            if rq_state["exists"]:

                if rq_state["status"] in (
                    "queued",
                    "deferred",
                    "scheduled"
                ):
                    logger.info(
                        "Skipping job still waiting in RQ | rq_job_id=%s",
                        old_rq_job_id
                    )
                    continue

                if (
                    rq_state["status"] == "started"
                    and not rq_state["expired"]
                ):
                    logger.info(
                        "Skipping active RQ execution | rq_job_id=%s",
                        old_rq_job_id
                    )
                    continue

            # STEP 3: Lock and recheck PostgreSQL.
            new_rq_job_id = str(uuid4())

            with SessionLocal() as db:

                ingestion_job = db.query(IngestionJob).filter(
                    IngestionJob.id == job_id
                ).with_for_update().first()

                if ingestion_job is None:
                    continue

                # Confirm the candidate is still stale and unchanged.
                if (
                    ingestion_job.status != "processing"
                    or ingestion_job.started_at is None
                    or ingestion_job.started_at >= stale_threshold
                    or ingestion_job.rq_job_id != old_rq_job_id
                    or ingestion_job.started_at != candidate_started_at
                ):
                    logger.info(
                        "Skipping stale recovery because job state changed "
                        "| ingestion_job_id=%s",
                        job_id
                    )
                    continue

                document = db.query(Document).filter(
                    Document.id == document_id
                ).first()

                if document is None:
                    logger.error(
                        "Document missing for stale ingestion job "
                        "| job_id=%s",
                        job_id
                    )
                    continue

                # STEP 4: Replace old RQ identity.
                ingestion_job.rq_job_id = new_rq_job_id
                ingestion_job.status = "queued"
                ingestion_job.started_at = None
                ingestion_job.error_message = None

                document.status = "queued"

                db.commit()

            # STEP 5: Dispatch after PostgreSQL commit.
            try:

                document_ingestion_queue.enqueue(
                    process_document,
                    document_id,
                    job_id=new_rq_job_id,
                    retry=Retry(
                        max=3,
                        interval=[10, 30, 60]
                    ),
                    on_failure=mark_document_ingestion_failed,
                    job_timeout=1800
                )

                recovered_count += 1

                logger.info(
                    "Stale ingestion job recovered "
                    "| document_id=%s "
                    "| old_rq_job_id=%s "
                    "| new_rq_job_id=%s",
                    document_id,
                    old_rq_job_id,
                    new_rq_job_id
                )

            except Exception:

                logger.exception(
                    "Failed to dispatch recovered job "
                    "| document_id=%s",
                    document_id
                )

        except Exception:

            logger.exception(
                "Stale job recovery failed "
                "| ingestion_job_id=%s",
                job_id
            )

    return recovered_count
