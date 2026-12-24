
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from rq.exceptions import NoSuchJobError

from app.workers.recovery_dispatcher import (
    find_stale_processing_jobs,
    is_rq_execution_expired,
    inspect_rq_job,
    get_rq_registry_state,
)


def test_find_stale_processing_jobs_returns_candidates(
    test_session_factory,
):
    with patch(
        "app.workers.recovery_dispatcher.SessionLocal",
        new=test_session_factory,
    ):
        jobs = find_stale_processing_jobs()

    assert isinstance(jobs, list)
    assert all(
        {"ingestion_job_id", "document_id", "rq_job_id",
         "started_at", "attempts"} <= job.keys()
        for job in jobs
    )


def test_is_rq_execution_expired_returns_true():
    registry = MagicMock()
    registry.get_expired_job_ids.return_value = ["expired-job"]

    with patch(
        "app.workers.recovery_dispatcher.StartedJobRegistry",
        return_value=registry,
    ):
        result = is_rq_execution_expired("expired-job")

    assert result is True


def test_is_rq_execution_expired_returns_false():
    registry = MagicMock()
    registry.get_expired_job_ids.return_value = []

    with patch(
        "app.workers.recovery_dispatcher.StartedJobRegistry",
        return_value=registry,
    ):
        result = is_rq_execution_expired("active-job")

    assert result is False


def test_inspect_rq_job_when_job_exists():
    registry = MagicMock()
    registry.get_expired_job_ids.return_value = []

    rq_job = MagicMock()
    rq_job.get_status.return_value = SimpleNamespace(value="started")

    with (
        patch(
            "app.workers.recovery_dispatcher.StartedJobRegistry",
            return_value=registry,
        ),
        patch(
            "app.workers.recovery_dispatcher.Job.fetch",
            return_value=rq_job,
        ),
    ):
        result = inspect_rq_job("existing-job")

    assert result == {
        "exists": True,
        "status": "started",
        "expired": False,
    }


def test_inspect_rq_job_when_job_is_missing():
    registry = MagicMock()
    registry.get_expired_job_ids.return_value = ["missing-job"]

    with (
        patch(
            "app.workers.recovery_dispatcher.StartedJobRegistry",
            return_value=registry,
        ),
        patch(
            "app.workers.recovery_dispatcher.Job.fetch",
            side_effect=NoSuchJobError,
        ),
    ):
        result = inspect_rq_job("missing-job")

    assert result == {
        "exists": False,
        "status": None,
        "expired": True,
    }


def test_get_rq_registry_state():
    started = MagicMock()
    started.get_job_ids.return_value = ["job-1"]
    started.get_expired_job_ids.return_value = ["job-2"]

    failed = MagicMock()
    failed.get_job_ids.return_value = ["job-3"]

    finished = MagicMock()
    finished.get_job_ids.return_value = ["job-4"]

    with (
        patch(
            "app.workers.recovery_dispatcher.StartedJobRegistry",
            return_value=started,
        ),
        patch(
            "app.workers.recovery_dispatcher.FailedJobRegistry",
            return_value=failed,
        ),
        patch(
            "app.workers.recovery_dispatcher.FinishedJobRegistry",
            return_value=finished,
        ),
    ):
        result = get_rq_registry_state("job-2")

    assert result == {
        "started": False,
        "expired": True,
        "failed": False,
        "finished": False,
    }
