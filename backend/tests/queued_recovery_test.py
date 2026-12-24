
import uuid
from unittest.mock import patch

from app.database.models import Document, IngestionJob, User
from app.workers.recovery_dispatcher import recover_queued_jobs


def test_queued_job_recovery(
    test_db_session,
    test_session_factory,
):
    db = test_db_session

    user_id = None
    document_id = None

    try:
        # Create an isolated test user.
        unique_id = uuid.uuid4().hex

        user = User(
            email=f"recovery-test-{unique_id}@example.com",
            hashed_password="test-only-hash",
            is_active=True,
        )
        db.add(user)
        db.flush()
        user_id = user.id

        # Create an isolated test document.
        document = Document(
            filename="queued-recovery-test.pdf",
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

        test_rq_job_id = f"recovery-test-{uuid.uuid4().hex}"

        ingestion_job = IngestionJob(
            document_id=document_id,
            rq_job_id=test_rq_job_id,
            status="queued",
            attempts=0,
            error_message=None,
        )
        db.add(ingestion_job)
        db.commit()

        # Route recovery operations to the isolated test DB.
        with patch(
            "app.workers.recovery_dispatcher.SessionLocal",
            new=test_session_factory,
        ):

            def run_recovery(rq_state=None, redis_error=False):
                def inspect_job(rq_job_id):
                    # Isolate our test job. Other queued jobs
                    # are treated as already existing in RQ.
                    if rq_job_id != test_rq_job_id:
                        return {
                            "exists": True,
                            "status": "queued",
                            "expired": False,
                        }

                    if redis_error:
                        raise ConnectionError("Redis unavailable")

                    return rq_state

                with (
                    patch(
                        "app.workers.recovery_dispatcher.inspect_rq_job",
                        side_effect=inspect_job,
                    ),
                    patch(
                        "app.workers.recovery_dispatcher.document_ingestion_queue.enqueue"
                    ) as mock_enqueue,
                ):
                    recovered = recover_queued_jobs()

                return recovered, mock_enqueue

            # TEST 1: Missing RQ job should be redispatched.
            recovered, mock_enqueue = run_recovery(
                rq_state={
                    "exists": False,
                    "status": None,
                    "expired": False,
                }
            )

            assert recovered == 1
            mock_enqueue.assert_called_once()

            assert (
                mock_enqueue.call_args.kwargs["job_id"]
                == test_rq_job_id
            )

            assert (
                mock_enqueue.call_args.args[1]
                == document_id
            )

            # TEST 2: Existing queued job should be skipped.
            recovered, mock_enqueue = run_recovery(
                rq_state={
                    "exists": True,
                    "status": "queued",
                    "expired": False,
                }
            )

            assert recovered == 0
            mock_enqueue.assert_not_called()

            # TEST 3: Existing started job should be skipped.
            recovered, mock_enqueue = run_recovery(
                rq_state={
                    "exists": True,
                    "status": "started",
                    "expired": False,
                }
            )

            assert recovered == 0
            mock_enqueue.assert_not_called()

            # TEST 4: Failed RQ job should be skipped.
            recovered, mock_enqueue = run_recovery(
                rq_state={
                    "exists": True,
                    "status": "failed",
                    "expired": False,
                }
            )

            assert recovered == 0
            mock_enqueue.assert_not_called()

            # TEST 5: Finished RQ job should be skipped.
            recovered, mock_enqueue = run_recovery(
                rq_state={
                    "exists": True,
                    "status": "finished",
                    "expired": False,
                }
            )

            assert recovered == 0
            mock_enqueue.assert_not_called()

                        # TEST 6: Deferred job should be skipped.
            recovered, mock_enqueue = run_recovery(
                rq_state={
                    "exists": True,
                    "status": "deferred",
                    "expired": False,
                }
            )

            assert recovered == 0
            mock_enqueue.assert_not_called()

            # TEST 7: Scheduled job should be skipped.
            recovered, mock_enqueue = run_recovery(
                rq_state={
                    "exists": True,
                    "status": "scheduled",
                    "expired": False,
                }
            )

            assert recovered == 0
            mock_enqueue.assert_not_called()

            # TEST 8: Enqueue failure should not count as recovery.
            with (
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
                    side_effect=ConnectionError("Redis enqueue failed"),
                ) as mock_enqueue,
            ):
                recovered = recover_queued_jobs()

            assert recovered == 0
            mock_enqueue.assert_called_once()

            # TEST 9: Redis connection failure should not dispatch.
            recovered, mock_enqueue = run_recovery(
                redis_error=True,
            )

            assert recovered == 0
            mock_enqueue.assert_not_called()

    finally:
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


