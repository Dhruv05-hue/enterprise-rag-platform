import threading
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import select

from app.database.models import Document, IngestionJob, User
from app.workers.document_worker import claim_ingestion_job


AUTHORIZED_RQ_JOB_ID = "authorized-test-job"
UNAUTHORIZED_RQ_JOB_ID = "unauthorized-test-job"


def test_atomic_ingestion_claim(
    test_db_session,
    test_session_factory,
):
    """
    Verify that:
    1. An unauthorized RQ job cannot claim an ingestion job.
    2. Only one competing worker can claim the job.
    3. The successful claim belongs to the authorized RQ job.

    All records are created and removed in the isolated test database.
    """

    db = test_db_session

    barrier = threading.Barrier(2, timeout=10)
    results = []
    errors = []
    results_lock = threading.Lock()
    worker_context = threading.local()

    document_id = None
    user_id = None

    def fake_get_current_job():
        return SimpleNamespace(id=worker_context.rq_job_id)

    def attempt_claim(worker_name, rq_job_id):
        try:
            worker_context.rq_job_id = rq_job_id

            with test_session_factory() as worker_db:
                barrier.wait()

                claimed = claim_ingestion_job(
                    worker_db,
                    document_id,
                )

                worker_db.commit()

                with results_lock:
                    results.append(
                        (worker_name, rq_job_id, claimed)
                    )

        except Exception as exc:
            with results_lock:
                errors.append((worker_name, exc))

    try:
        # --------------------------------------------------
        # STEP 1: Create isolated test records
        # --------------------------------------------------

        unique_id = uuid.uuid4().hex

        user = User(
            email=f"atomic-test-{unique_id}@example.com",
            hashed_password="test-only-hash",
            is_active=True,
        )

        db.add(user)
        db.flush()

        user_id = user.id

        document = Document(
            filename="atomic-claim-test.pdf",
            sha256=uuid.uuid4().hex + uuid.uuid4().hex,
            file_size=100,
            status="queued",
            ownership_type="user",
            owner_user_id=user_id,
            organization_id=None,
            uploaded_by_user_id=user_id,
            access_scope="restricted",
        )

        db.add(document)
        db.flush()

        document_id = document.id

        ingestion_job = IngestionJob(
            document_id=document_id,
            rq_job_id=AUTHORIZED_RQ_JOB_ID,
            status="queued",
            attempts=0,
            error_message=None,
        )

        db.add(ingestion_job)

        # Commit is necessary because the competing workers
        # use independent database sessions.
        db.commit()

        # --------------------------------------------------
        # STEP 2: Unauthorized job must not claim
        # --------------------------------------------------

        with patch(
            "app.workers.document_worker.get_current_job",
            return_value=SimpleNamespace(
                id=UNAUTHORIZED_RQ_JOB_ID
            ),
        ):
            claimed = claim_ingestion_job(db, document_id)

        db.commit()

        assert claimed is None, (
            "Unauthorized RQ job was incorrectly allowed to claim."
        )

        # --------------------------------------------------
        # STEP 3: Two workers compete for the same job
        # --------------------------------------------------

        # The job remains queued and owned by the authorized RQ ID.
        with patch(
            "app.workers.document_worker.get_current_job",
            side_effect=fake_get_current_job,
        ):
            thread1 = threading.Thread(
                target=attempt_claim,
                args=("Worker 1", AUTHORIZED_RQ_JOB_ID),
            )

            thread2 = threading.Thread(
                target=attempt_claim,
                args=("Worker 2", UNAUTHORIZED_RQ_JOB_ID),
            )

            thread1.start()
            thread2.start()

            thread1.join(timeout=15)
            thread2.join(timeout=15)

        assert not thread1.is_alive(), "Worker 1 did not finish."
        assert not thread2.is_alive(), "Worker 2 did not finish."

        assert not errors, f"Worker thread errors: {errors}"

        # --------------------------------------------------
        # STEP 4: Verify claim results
        # --------------------------------------------------

        successful_claims = sum(
            1
            for _, _, result in results
            if result is not None
        )

        authorized_claims = sum(
            1
            for _, rq_job_id, result in results
            if (
                rq_job_id == AUTHORIZED_RQ_JOB_ID
                and result is not None
            )
        )

        unauthorized_claims = sum(
            1
            for _, rq_job_id, result in results
            if (
                rq_job_id == UNAUTHORIZED_RQ_JOB_ID
                and result is not None
            )
        )

        assert successful_claims == 1, (
            f"Expected exactly one successful claim, "
            f"got {successful_claims}."
        )

        assert authorized_claims == 1, (
            "Authorized RQ job did not successfully claim."
        )

        assert unauthorized_claims == 0, (
            "Unauthorized RQ job successfully claimed."
        )

        # --------------------------------------------------
        # STEP 5: Verify final database state
        # --------------------------------------------------

        db.expire_all()

        final_job = db.execute(
            select(IngestionJob).where(
                IngestionJob.document_id == document_id
            )
        ).scalar_one()

        assert final_job.status == "processing"
        assert final_job.attempts == 1
        assert final_job.rq_job_id == AUTHORIZED_RQ_JOB_ID

    finally:
        # --------------------------------------------------
        # STEP 6: Remove only records created by this test
        # --------------------------------------------------

        db.rollback()

        if document_id is not None:
            document = db.get(Document, document_id)

            if document is not None:
                db.delete(document)

        if user_id is not None:
            user = db.get(User, user_id)

            if user is not None:
                db.delete(user)

        db.commit()