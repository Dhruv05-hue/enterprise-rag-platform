
import threading

from sqlalchemy import update

from app.database.session import SessionLocal
from app.database.models import Document, IngestionJob
from app.workers.document_worker import claim_ingestion_job


DOCUMENT_ID = 19

barrier = threading.Barrier(2)
results = []
results_lock = threading.Lock()


def attempt_claim(worker_name):
    with SessionLocal() as db:
        barrier.wait()

        claimed = claim_ingestion_job(db, DOCUMENT_ID)
        db.commit()

        with results_lock:
            results.append((worker_name, claimed))


# Temporarily prepare the completed job for testing.
with SessionLocal() as db:
    db.execute(
        update(IngestionJob)
        .where(IngestionJob.document_id == DOCUMENT_ID)
        .values(status="queued", error_message=None)
    )

    db.execute(
        update(Document)
        .where(Document.id == DOCUMENT_ID)
        .values(status="queued")
    )

    db.commit()


try:
    thread1 = threading.Thread(
        target=attempt_claim,
        args=("Worker 1",)
    )

    thread2 = threading.Thread(
        target=attempt_claim,
        args=("Worker 2",)
    )

    thread1.start()
    thread2.start()

    thread1.join()
    thread2.join()

    print("\nClaim results:")
    for worker, result in results:
        print(f"{worker}: {result}")

    successful_claims = sum(
        1 for _, result in results if result
    )

    print(f"\nSuccessful claims: {successful_claims}")

finally:
    # Restore document 19's original completed state.
    with SessionLocal() as db:
        db.execute(
            update(IngestionJob)
            .where(IngestionJob.document_id == DOCUMENT_ID)
            .values(status="completed", error_message=None)
        )

        db.execute(
            update(Document)
            .where(Document.id == DOCUMENT_ID)
            .values(status="processed")
        )

        db.commit()

    print("\nDocument 19 restored to completed state.")
