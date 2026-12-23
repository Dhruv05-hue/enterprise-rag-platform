
from sqlalchemy import update

from app.database.session import SessionLocal
from app.database.models import IngestionJob
from app.workers.document_worker import verify_ingestion_attempt


DOCUMENT_ID = 21

with SessionLocal() as db:
    try:
        # Temporarily simulate a newer worker attempt.
        result = db.execute(
            update(IngestionJob)
            .where(IngestionJob.document_id == DOCUMENT_ID)
            .values(status="processing", attempts=2)
        )

        if result.rowcount != 1:
            raise RuntimeError("Ingestion job not found.")

        # Current attempt should be accepted.
        verify_ingestion_attempt(db, DOCUMENT_ID, 2)
        print("PASS: Current attempt 2 was accepted.")

        # Older attempt should be rejected.
        try:
            verify_ingestion_attempt(db, DOCUMENT_ID, 1)
            raise AssertionError("Older attempt was incorrectly accepted.")
        except RuntimeError as exc:
            if "no longer owns" not in str(exc):
                raise

        print("PASS: Older attempt 1 was rejected.")

    finally:
        # Restore the original database state.
        db.rollback()

print("Database changes rolled back.")
