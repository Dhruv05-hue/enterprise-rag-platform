
from datetime import datetime, timezone
import logging
from pathlib import Path

from sqlalchemy import select, update

from rq import get_current_job

from app.ingestion.storage_service import STORAGE_DIR
from app.database.session import SessionLocal
from app.database.models import (
    Document,
    DocumentPage,
    DocumentChunk,
    IngestionJob,
)
from app.ingestion.document_pipeline import process_pdf
from app.ingestion.document_service import (
    update_document_status,
    save_document_pages,
    generate_and_save_chunks,
)
from app.ingestion.embedding_service import generate_embeddings


logger = logging.getLogger(__name__)


# --------------------------------------------------
# STEP 1: Atomically claim an ingestion job
# --------------------------------------------------


def claim_ingestion_job(db, document_id: int) -> int | None:
    """
    Atomically claim a queued ingestion job.

    Only the currently authorized RQ job can claim it.

    Returns the new attempt number if successful.
    Returns None if the job cannot be claimed.
    """

    current_job = get_current_job()

    if current_job is None:
        raise RuntimeError(
            "Document ingestion must be executed by an RQ worker."
        )

    statement = (
        update(IngestionJob)
        .where(
            IngestionJob.document_id == document_id,
            IngestionJob.status == "queued",
            IngestionJob.rq_job_id == current_job.id,
        )
        .values(
            status="processing",
            attempts=IngestionJob.attempts + 1,
            started_at=datetime.now(timezone.utc),
            error_message=None,
        )
        .returning(IngestionJob.attempts)
    )

    claimed_attempt = db.execute(
        statement
    ).scalar_one_or_none()

    return claimed_attempt



# --------------------------------------------------
# STEP 2: Verify worker ownership
# --------------------------------------------------

def verify_ingestion_attempt(
    db,
    document_id: int,
    attempt_number: int
):
    """
    Verify that the current RQ worker still owns the
    ingestion attempt.

    Ownership is verified using:
    1. RQ job identity
    2. Attempt number
    3. Processing status

    Locks the ingestion job row until the transaction
    commits or rolls back.
    """

    current_job = get_current_job()

    if current_job is None:
        raise RuntimeError(
            "Document ingestion must be executed by an RQ worker."
        )

    job = db.execute(
        select(IngestionJob)
        .where(
            IngestionJob.document_id == document_id
        )
        .with_for_update()
    ).scalar_one_or_none()

    if job is None:
        raise ValueError(
            f"Ingestion job for document {document_id} not found."
        )

    if (
        job.status != "processing"
        or job.attempts != attempt_number
        or job.rq_job_id != current_job.id
    ):
        raise RuntimeError(
            f"Worker no longer owns ingestion attempt "
            f"{attempt_number} for document {document_id}."
        )

    return job


# --------------------------------------------------
# STEP 3: Main document ingestion worker
# --------------------------------------------------

def process_document(document_id: int):
    """
    Process a document asynchronously through an RQ worker.

    Uses attempt-based fencing to prevent an outdated
    worker from modifying a newer ingestion attempt.
    """

    # --------------------------------------------------
    # STEP 1: Claim the ingestion job
    # --------------------------------------------------

    with SessionLocal() as db:

        document = db.get(Document, document_id)

        if document is None:
            raise ValueError(
                f"Document {document_id} not found."
            )

        job = db.execute(
            select(IngestionJob).where(
                IngestionJob.document_id == document_id
            )
        ).scalar_one_or_none()

        if job is None:
            raise ValueError(
                f"Ingestion job for document {document_id} not found."
            )

        # Avoid processing an already completed document.
        if job.status == "completed":
            return {
                "status": "completed",
                "document_id": document_id
            }

        # Atomically claim the queued job.
        claimed_attempt = claim_ingestion_job(
            db,
            document_id
        )

        if claimed_attempt is None:

            logger.warning(
                "Ingestion job could not be claimed "
                "| document_id=%s | status=%s",
                document_id,
                job.status
            )

            return {
                "status": "skipped",
                "document_id": document_id,
                "reason": "Job is not available for processing."
            }

        update_document_status(
            db,
            document,
            "processing"
        )

        db.commit()

        pdf_path = (
            STORAGE_DIR / Path(document.storage_path).name
        )

    # Preserve this worker's attempt number.
    attempt_number = claimed_attempt

    try:

        # --------------------------------------------------
        # STEP 2: Extract and preprocess PDF
        # --------------------------------------------------

        if not pdf_path.is_file():
            raise FileNotFoundError(
                f"Stored PDF file not found: {pdf_path}"
            )

        pages = process_pdf(str(pdf_path))

        # --------------------------------------------------
        # STEP 3: Save pages and generate chunks
        # --------------------------------------------------

        with SessionLocal() as db:

            verify_ingestion_attempt(
                db,
                document_id,
                attempt_number
            )

            document = db.get(Document, document_id)

            if document is None:
                raise ValueError(
                    "Document no longer exists."
                )

            save_document_pages(
                db,
                document_id,
                pages
            )

            chunk_count = generate_and_save_chunks(
                db,
                document_id
            )

            db.commit()

        # --------------------------------------------------
        # STEP 4: Fetch chunk IDs and text
        # --------------------------------------------------

        with SessionLocal() as db:

            statement = (
                select(
                    DocumentChunk.id,
                    DocumentChunk.text
                )
                .join(
                    DocumentPage,
                    DocumentChunk.document_page_id
                    == DocumentPage.id
                )
                .where(
                    DocumentPage.document_id == document_id
                )
                .order_by(
                    DocumentPage.page_number,
                    DocumentChunk.chunk_index
                )
            )

            chunks = db.execute(statement).all()

        # --------------------------------------------------
        # STEP 5: Generate embeddings
        # --------------------------------------------------
        
        if not chunks:
            raise ValueError(
                "Document ingestion produced no searchable chunks."
            )
        chunk_ids = [
            chunk.id for chunk in chunks
        ]

        chunk_texts = [
            chunk.text for chunk in chunks
        ]

        embeddings = generate_embeddings(
            chunk_texts,
            text_type="passage"
        )

        if len(chunk_ids) != len(embeddings):
            raise ValueError(
                "Embedding count does not match chunk count."
            )

        # --------------------------------------------------
        # STEP 6: Save embeddings and complete the job
        # --------------------------------------------------

        with SessionLocal() as db:

            verify_ingestion_attempt(
                db,
                document_id,
                attempt_number
            )

            for chunk_id, embedding in zip(
                chunk_ids,
                embeddings
            ):

                chunk = db.get(
                    DocumentChunk,
                    chunk_id
                )

                if chunk is None:
                    raise ValueError(
                        f"Chunk {chunk_id} no longer exists."
                    )

                chunk.embedding = embedding

            document = db.get(
                Document,
                document_id
            )

            if document is None:
                raise ValueError(
                    "Document no longer exists."
                )

            job = db.execute(
                select(IngestionJob).where(
                    IngestionJob.document_id == document_id
                )
            ).scalar_one()

            update_document_status(
                db,
                document,
                "processed"
            )

            job.status = "completed"
            job.completed_at = datetime.now(timezone.utc)
            job.error_message = None

            db.commit()

        logger.info(
            "Document ingestion completed "
            "| document_id=%s | chunks=%s | attempt=%s",
            document_id,
            chunk_count,
            attempt_number
        )

        return {
            "status": "completed",
            "document_id": document_id,
            "chunks": chunk_count
        }

    except Exception as exc:

        logger.exception(
            "Document ingestion failed "
            "| document_id=%s | attempt=%s",
            document_id,
            attempt_number
        )

        # Check whether RQ has another retry available.
        current_job = get_current_job()

        if current_job and current_job.retries_left > 0:

            with SessionLocal() as db:

                # Lock before checking and changing ownership.
                job = db.execute(
                    select(IngestionJob)
                    .where(
                        IngestionJob.document_id == document_id
                    )
                    .with_for_update()
                ).scalar_one_or_none()

                document = db.get(
                    Document,
                    document_id
                )

                if (
                    job
                    and job.status == "processing"
                    and job.attempts == attempt_number
                    and job.rq_job_id == current_job.id
                ):

                    job.status = "queued"
                    job.error_message = str(exc)

                    if document:
                        update_document_status(
                            db,
                            document,
                            "queued"
                        )

                    db.commit()

                    logger.warning(
                        "Ingestion job reset for retry "
                        "| document_id=%s | retries_left=%s",
                        document_id,
                        current_job.retries_left
                    )

                else:

                    logger.warning(
                        "Retry reset skipped because worker "
                        "no longer owns attempt "
                        "| document_id=%s | attempt=%s",
                        document_id,
                        attempt_number
                    )

        # RQ must receive the exception to schedule its retry
        # or invoke the final failure callback.
        raise


# --------------------------------------------------
# STEP 7: Handle final RQ failure
# --------------------------------------------------

def mark_document_ingestion_failed(
    rq_job,
    connection,
    exc_type,
    exc_value,
    traceback
):
    """
    Mark document and ingestion job as failed only
    when RQ has exhausted all configured retries.
    """

    if rq_job.retries_left and rq_job.retries_left > 0:

        logger.warning(
            "Document ingestion will be retried "
            "| rq_job_id=%s | retries_left=%s",
            rq_job.id,
            rq_job.retries_left
        )

        return

    try:

        document_id = rq_job.args[0]

        with SessionLocal() as db:

            # Lock the job before final failure reconciliation.
            job = db.execute(
                select(IngestionJob)
                .where(
                    IngestionJob.document_id == document_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            document = db.get(
                Document,
                document_id
            )

            # Only reconcile a job that still corresponds
            # to this RQ job and is currently processing.
            if (
                job is None
                or job.rq_job_id != rq_job.id
                or job.status != "processing"
            ):

                logger.warning(
                    "Final failure callback skipped "
                    "| document_id=%s | rq_job_id=%s",
                    document_id,
                    rq_job.id
                )

                return

            if document is not None:

                update_document_status(
                    db,
                    document,
                    "failed"
                )

            job.status = "failed"
            job.error_message = (
                "Document ingestion failed after "
                "all retry attempts."
            )

            db.commit()

        logger.error(
            "Document ingestion permanently failed "
            "| document_id=%s",
            document_id
        )

    except Exception:

        logger.exception(
            "Could not update final ingestion failure status "
            "| rq_job_id=%s",
            rq_job.id
        )
