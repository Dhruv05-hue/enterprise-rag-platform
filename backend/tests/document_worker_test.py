
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.database.models import Document, IngestionJob, User
from app.workers.document_worker import process_document
from app.workers.document_worker import (
    process_document,
    claim_ingestion_job,
    verify_ingestion_attempt,
    mark_document_ingestion_failed,
)

@pytest.fixture
def worker_records(test_db_session):
    """
    Creates isolated document and ingestion records
    in enterprise_rag_test.
    """

    db = test_db_session
    unique_id = uuid.uuid4().hex

    user = User(
        email=f"worker-test-{unique_id}@example.com",
        hashed_password="test-only-hash",
        is_active=True,
    )
    db.add(user)
    db.flush()

    document = Document(
        filename="worker-test.pdf",
        sha256=uuid.uuid4().hex + uuid.uuid4().hex,
        file_size=100,
        status="queued",
        storage_path=f"documents/{unique_id}.pdf",
        ownership_type="user",
        owner_user_id=user.id,
        organization_id=None,
        uploaded_by_user_id=user.id,
        access_scope="restricted",
    )
    db.add(document)
    db.flush()

    rq_job_id = f"worker-rq-{unique_id}"

    job = IngestionJob(
        document_id=document.id,
        rq_job_id=rq_job_id,
        status="queued",
        attempts=0,
        error_message=None,
    )
    db.add(job)
    db.commit()

    yield {
        "document_id": document.id,
        "user_id": user.id,
        "rq_job_id": rq_job_id,
    }

    # Remove committed test records.
    db.rollback()
    db.expire_all()

    document = db.get(Document, document.id)
    if document is not None:
        db.delete(document)

    user = db.get(User, user.id)
    if user is not None:
        db.delete(user)

    db.commit()


def test_process_document_rejects_missing_document(
    test_session_factory,
):
    with patch(
        "app.workers.document_worker.SessionLocal",
        new=test_session_factory,
    ):
        with pytest.raises(ValueError, match="not found"):
            process_document(-999999)


def test_process_document_returns_completed_without_reprocessing(
    test_db_session,
    test_session_factory,
    worker_records,
):
    db = test_db_session
    document_id = worker_records["document_id"]

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    job.status = "completed"
    db.commit()

    with (
        patch(
            "app.workers.document_worker.SessionLocal",
            new=test_session_factory,
        ),
        patch(
            "app.workers.document_worker.get_current_job",
        ) as mock_current_job,
        patch(
            "app.workers.document_worker.process_pdf",
        ) as mock_process_pdf,
    ):
        result = process_document(document_id)

    assert result == {
        "status": "completed",
        "document_id": document_id,
    }

    # A completed job must not start another worker attempt.
    mock_current_job.assert_not_called()
    mock_process_pdf.assert_not_called()


def test_process_document_skips_job_that_cannot_be_claimed(
    test_db_session,
    test_session_factory,
    worker_records,
):
    db = test_db_session
    document_id = worker_records["document_id"]

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    job.status = "processing"
    job.attempts = 1
    db.commit()

    with (
        patch(
            "app.workers.document_worker.SessionLocal",
            new=test_session_factory,
        ),
        patch(
            "app.workers.document_worker.get_current_job",
            return_value=SimpleNamespace(
                id=worker_records["rq_job_id"]
            ),
        ),
        patch(
            "app.workers.document_worker.process_pdf",
        ) as mock_process_pdf,
    ):
        result = process_document(document_id)

    assert result["status"] == "skipped"
    assert result["document_id"] == document_id

    mock_process_pdf.assert_not_called()


def test_process_document_resets_job_when_retry_is_available(
    test_db_session,
    test_session_factory,
    worker_records,
):
    db = test_db_session
    document_id = worker_records["document_id"]
    rq_job_id = worker_records["rq_job_id"]

    # The storage file deliberately does not exist.
    current_job = SimpleNamespace(
        id=rq_job_id,
        retries_left=2,
    )

    with (
        patch(
            "app.workers.document_worker.SessionLocal",
            new=test_session_factory,
        ),
        patch(
            "app.workers.document_worker.get_current_job",
            return_value=current_job,
        ),
    ):
        with pytest.raises(FileNotFoundError):
            process_document(document_id)

    db.expire_all()

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    document = db.get(Document, document_id)

    # The failed attempt should be returned to the queue.
    assert job.status == "queued"
    assert job.attempts == 1
    assert job.error_message is not None
    assert "Stored PDF file not found" in job.error_message

    assert document.status == "queued"


def test_stale_worker_cannot_save_pages_after_ownership_changes(
    test_db_session,
    test_session_factory,
    worker_records,
    tmp_path,
):
    db = test_db_session
    document_id = worker_records["document_id"]
    rq_job_id = worker_records["rq_job_id"]

    # Create the PDF file expected by the worker.
    document = db.get(Document, document_id)

    pdf_path = tmp_path / document.storage_path.split("/")[-1]
    pdf_path.write_bytes(b"test pdf content")

    current_job = SimpleNamespace(
        id=rq_job_id,
        retries_left=0,
    )

    def replace_job_ownership(*args, **kwargs):
        # Simulate a newer ingestion attempt taking ownership.
        with test_session_factory() as other_db:
            job = other_db.query(IngestionJob).filter(
                IngestionJob.document_id == document_id
            ).one()

            job.rq_job_id = f"newer-{uuid.uuid4().hex}"
            other_db.commit()

        return []

    with (
        patch(
            "app.workers.document_worker.SessionLocal",
            new=test_session_factory,
        ),
        patch(
            "app.workers.document_worker.STORAGE_DIR",
            tmp_path,
        ),
        patch(
            "app.workers.document_worker.get_current_job",
            return_value=current_job,
        ),
        patch(
            "app.workers.document_worker.process_pdf",
            side_effect=replace_job_ownership,
        ),
        patch(
            "app.workers.document_worker.save_document_pages",
        ) as mock_save_pages,
    ):
        with pytest.raises(RuntimeError):
            process_document(document_id)

    db.expire_all()

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    document = db.get(Document, document_id)

    # The stale worker must not save pages or reset the newer attempt.
    mock_save_pages.assert_not_called()

    assert job.status == "processing"
    assert job.rq_job_id != rq_job_id
    assert job.attempts == 1
    assert document.status == "processing"



from app.database.models import DocumentPage, DocumentChunk


def test_process_document_completes_full_ingestion_lifecycle(
    test_db_session,
    test_session_factory,
    worker_records,
    tmp_path,
):
    db = test_db_session
    document_id = worker_records["document_id"]
    rq_job_id = worker_records["rq_job_id"]

    document = db.get(Document, document_id)
    pdf_path = tmp_path / document.storage_path.split("/")[-1]
    pdf_path.write_bytes(b"test pdf content")

    current_job = SimpleNamespace(
        id=rq_job_id,
        retries_left=0,
    )

    def mock_save_pages(session, doc_id, pages):
        page = DocumentPage(
            document_id=doc_id,
            page_number=1,
            text="This is a test page.",
            original_text="This is a test page.",
            extraction_method="native",
            quality="good",
            needs_ocr=False,
            character_count=len("This is a test page."),
        )
        session.add(page)
        session.flush()

    def mock_generate_chunks(session, doc_id):
        page = session.query(DocumentPage).filter(
            DocumentPage.document_id == doc_id
        ).one()

        chunk = DocumentChunk(
            document_page_id=page.id,
            chunk_index=0,
            text="This is a test chunk.",
            character_count=len("This is a test chunk."),
        )
        session.add(chunk)
        session.flush()

        return 1

    fake_pages = [
        {
            "page_number": 1,
            "text": "This is a test page.",
            "original_text": "This is a test page.",
            "extraction_method": "native",
            "quality": "good",
            "needs_ocr": False,
            "character_count": len("This is a test page."),
        }
    ]

    fake_embedding = [0.1] * 384

    with (
        patch(
            "app.workers.document_worker.SessionLocal",
            new=test_session_factory,
        ),
        patch(
            "app.workers.document_worker.STORAGE_DIR",
            tmp_path,
        ),
        patch(
            "app.workers.document_worker.get_current_job",
            return_value=current_job,
        ),
        patch(
            "app.workers.document_worker.process_pdf",
            return_value=fake_pages,
        ) as mock_process_pdf,
        patch(
            "app.workers.document_worker.save_document_pages",
            side_effect=mock_save_pages,
        ) as mock_save_pages_fn,
        patch(
            "app.workers.document_worker.generate_and_save_chunks",
            side_effect=mock_generate_chunks,
        ) as mock_generate_chunks_fn,
        patch(
            "app.workers.document_worker.generate_embeddings",
            return_value=[fake_embedding],
        ) as mock_embeddings,
    ):
        result = process_document(document_id)

    db.expire_all()

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    document = db.get(Document, document_id)

    page = db.query(DocumentPage).filter(
        DocumentPage.document_id == document_id
    ).one()

    chunk = db.query(DocumentChunk).filter(
        DocumentChunk.document_page_id == page.id
    ).one()

    assert result["status"] == "completed"
    assert result["document_id"] == document_id

    assert document.status == "processed"
    assert job.status == "completed"
    assert job.attempts == 1
    assert job.error_message is None

    assert page.text == "This is a test page."
    assert page.extraction_method == "native"
    assert chunk.text == "This is a test chunk."
    assert len(chunk.embedding) == 384

    mock_process_pdf.assert_called_once()
    mock_save_pages_fn.assert_called_once()
    mock_generate_chunks_fn.assert_called_once()
    mock_embeddings.assert_called_once()



def test_process_document_fails_when_no_searchable_chunks_exist(
    test_db_session,
    test_session_factory,
    worker_records,
    tmp_path,
):
    db = test_db_session
    document_id = worker_records["document_id"]
    rq_job_id = worker_records["rq_job_id"]

    document = db.get(Document, document_id)
    pdf_path = tmp_path / document.storage_path.split("/")[-1]
    pdf_path.write_bytes(b"test pdf content")

    current_job = SimpleNamespace(
        id=rq_job_id,
        retries_left=0,
    )

    fake_pages = [
        {
            "page_number": 1,
            "text": "A page with no searchable content.",
            "original_text": "A page with no searchable content.",
            "extraction_method": "native",
            "quality": "good",
            "needs_ocr": False,
            "character_count": 35,
        }
    ]

    def save_test_page(session, doc_id, pages):
        session.add(
            DocumentPage(
                document_id=doc_id,
                page_number=1,
                text="A page with no searchable content.",
                original_text="A page with no searchable content.",
                extraction_method="native",
                quality="good",
                needs_ocr=False,
                character_count=35,
            )
        )
        session.flush()

    with (
        patch(
            "app.workers.document_worker.SessionLocal",
            new=test_session_factory,
        ),
        patch(
            "app.workers.document_worker.STORAGE_DIR",
            tmp_path,
        ),
        patch(
            "app.workers.document_worker.get_current_job",
            return_value=current_job,
        ),
        patch(
            "app.workers.document_worker.process_pdf",
            return_value=fake_pages,
        ),
        patch(
            "app.workers.document_worker.save_document_pages",
            side_effect=save_test_page,
        ),
        patch(
            "app.workers.document_worker.generate_and_save_chunks",
            return_value=0,
        ),
        patch(
            "app.workers.document_worker.generate_embeddings",
        ) as mock_embeddings,
    ):
        with pytest.raises(ValueError):
            process_document(document_id)

    db.expire_all()

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    document = db.get(Document, document_id)

    assert job.status == "processing"
    assert document.status == "processing"

    # Embedding generation must never start without chunks.
    mock_embeddings.assert_not_called()


def test_process_document_fails_when_embedding_count_mismatches_chunks(
    test_db_session,
    test_session_factory,
    worker_records,
    tmp_path,
):
    db = test_db_session
    document_id = worker_records["document_id"]
    rq_job_id = worker_records["rq_job_id"]

    document = db.get(Document, document_id)
    pdf_path = tmp_path / document.storage_path.split("/")[-1]
    pdf_path.write_bytes(b"test pdf content")

    current_job = SimpleNamespace(
        id=rq_job_id,
        retries_left=0,
    )

    fake_pages = [
        {
            "page_number": 1,
            "text": "Test page content.",
            "original_text": "Test page content.",
            "extraction_method": "native",
            "quality": "good",
            "needs_ocr": False,
            "character_count": 19,
        }
    ]

    def save_test_page(session, doc_id, pages):
        page = DocumentPage(
            document_id=doc_id,
            page_number=1,
            text="Test page content.",
            original_text="Test page content.",
            extraction_method="native",
            quality="good",
            needs_ocr=False,
            character_count=19,
        )
        session.add(page)
        session.flush()

    def create_two_chunks(session, doc_id):
        page = session.query(DocumentPage).filter(
            DocumentPage.document_id == doc_id
        ).one()

        session.add_all([
            DocumentChunk(
                document_page_id=page.id,
                chunk_index=0,
                text="First test chunk.",
                character_count=17,
            ),
            DocumentChunk(
                document_page_id=page.id,
                chunk_index=1,
                text="Second test chunk.",
                character_count=18,
            ),
        ])
        session.flush()

        return 2

    with (
        patch(
            "app.workers.document_worker.SessionLocal",
            new=test_session_factory,
        ),
        patch(
            "app.workers.document_worker.STORAGE_DIR",
            tmp_path,
        ),
        patch(
            "app.workers.document_worker.get_current_job",
            return_value=current_job,
        ),
        patch(
            "app.workers.document_worker.process_pdf",
            return_value=fake_pages,
        ),
        patch(
            "app.workers.document_worker.save_document_pages",
            side_effect=save_test_page,
        ),
        patch(
            "app.workers.document_worker.generate_and_save_chunks",
            side_effect=create_two_chunks,
        ),
        patch(
            "app.workers.document_worker.generate_embeddings",
            return_value=[[0.1] * 384],
        ),
    ):
        with pytest.raises(ValueError):
            process_document(document_id)

    db.expire_all()

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    document = db.get(Document, document_id)

    assert job.status == "processing"
    assert document.status == "processing"
    assert job.attempts == 1


from app.workers.document_worker import mark_document_ingestion_failed


def test_failure_callback_marks_current_job_and_document_failed(
    test_db_session,
    test_session_factory,
    worker_records,
):
    db = test_db_session
    document_id = worker_records["document_id"]
    rq_job_id = worker_records["rq_job_id"]

    # Simulate a job that was claimed by the worker.
    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    document = db.get(Document, document_id)

    job.status = "processing"
    job.attempts = 1
    document.status = "processing"

    db.commit()

    rq_job = SimpleNamespace(
        id=rq_job_id,
        args=(document_id,),
        retries_left=0,
    )

    with (
        patch(
            "app.workers.document_worker.SessionLocal",
            new=test_session_factory,
        ),
    ):
        mark_document_ingestion_failed(
            rq_job,
            None,
            RuntimeError,
            RuntimeError("Test ingestion failure"),
            None,
        )

    db.expire_all()

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    document = db.get(Document, document_id)

    assert job.status == "failed"
    assert job.error_message is not None
    assert document.status == "failed"


def test_failure_callback_ignores_stale_rq_job(
    test_db_session,
    test_session_factory,
    worker_records,
):
    db = test_db_session
    document_id = worker_records["document_id"]
    old_rq_job_id = worker_records["rq_job_id"]

    new_rq_job_id = f"newer-{uuid.uuid4().hex}"

    # Simulate a newer worker attempt owning the job.
    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    document = db.get(Document, document_id)

    job.status = "processing"
    job.attempts = 2
    job.rq_job_id = new_rq_job_id
    document.status = "processing"

    db.commit()

    # Old RQ job invokes the failure callback.
    old_rq_job = SimpleNamespace(
        id=old_rq_job_id,
        args=(document_id,),
        retries_left=0,
    )

    with patch(
        "app.workers.document_worker.SessionLocal",
        new=test_session_factory,
    ):
        mark_document_ingestion_failed(
            old_rq_job,
            None,
            RuntimeError,
            RuntimeError("Old worker failure"),
            None,
        )

    db.expire_all()

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    document = db.get(Document, document_id)

    assert job.status == "processing"
    assert job.rq_job_id == new_rq_job_id
    assert job.attempts == 2
    assert document.status == "processing"
def test_claim_ingestion_job_rejects_missing_rq_context(
    test_db_session,
    worker_records,
):
    with patch(
        "app.workers.document_worker.get_current_job",
        return_value=None,
    ):
        with pytest.raises(
            RuntimeError,
            match="must be executed by an RQ worker",
        ):
            claim_ingestion_job(
                test_db_session,
                worker_records["document_id"],
            )



def test_verify_ingestion_attempt_rejects_missing_rq_context(
    test_db_session,
    worker_records,
):
    with patch(
        "app.workers.document_worker.get_current_job",
        return_value=None,
    ):
        with pytest.raises(
            RuntimeError,
            match="must be executed by an RQ worker",
        ):
            verify_ingestion_attempt(
                test_db_session,
                worker_records["document_id"],
                1,
            )



def test_verify_ingestion_attempt_rejects_missing_job(
    test_db_session,
    worker_records,
):
    document_id = worker_records["document_id"]

    with patch(
        "app.workers.document_worker.get_current_job",
        return_value=SimpleNamespace(
            id=worker_records["rq_job_id"]
        ),
    ):
        job = test_db_session.query(IngestionJob).filter(
            IngestionJob.document_id == document_id
        ).one()

        test_db_session.delete(job)
        test_db_session.flush()

        with pytest.raises(
            ValueError,
            match="Ingestion job.*not found",
        ):
            verify_ingestion_attempt(
                test_db_session,
                document_id,
                1,
            )



def test_process_document_rejects_missing_ingestion_job(
    test_db_session,
    test_session_factory,
    worker_records,
):
    document_id = worker_records["document_id"]

    job = test_db_session.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    test_db_session.delete(job)
    test_db_session.commit()

    with patch(
        "app.workers.document_worker.SessionLocal",
        new=test_session_factory,
    ):
        with pytest.raises(
            ValueError,
            match="Ingestion job.*not found",
        ):
            process_document(document_id)


def test_failure_callback_does_not_mark_failed_when_retries_remain(
    test_db_session,
    test_session_factory,
    worker_records,
):
    db = test_db_session
    document_id = worker_records["document_id"]
    rq_job_id = worker_records["rq_job_id"]

    rq_job = SimpleNamespace(
        id=rq_job_id,
        args=(document_id,),
        retries_left=2,
    )

    with patch(
        "app.workers.document_worker.SessionLocal",
        new=test_session_factory,
    ):
        mark_document_ingestion_failed(
            rq_job,
            None,
            RuntimeError,
            RuntimeError("Temporary failure"),
            None,
        )

    db.expire_all()

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()

    document = db.get(Document, document_id)

    assert job.status == "queued"
    assert document.status == "queued"



def test_stale_worker_cannot_reset_newer_attempt_after_failure(
    test_db_session,
    test_session_factory,
    worker_records,
    tmp_path,
):
    db = test_db_session
    document_id = worker_records["document_id"]
    old_rq_job_id = worker_records["rq_job_id"]
    new_rq_job_id = str(uuid.uuid4())

    document = db.get(Document, document_id)
    pdf_path = tmp_path / document.storage_path.split("/")[-1]
    pdf_path.write_bytes(b"%PDF-1.4 test")

    current_job = SimpleNamespace(
        id=old_rq_job_id,
        retries_left=1,
    )

    def simulate_newer_attempt(*args, **kwargs):
        with test_session_factory() as other_db:
            job = other_db.query(IngestionJob).filter(
                IngestionJob.document_id == document_id
            ).one()

            job.rq_job_id = new_rq_job_id
            other_db.commit()

        raise RuntimeError("Temporary processing failure")

    with (
        patch(
            "app.workers.document_worker.get_current_job",
            return_value=current_job,
        ),
        patch(
            "app.workers.document_worker.STORAGE_DIR",
            tmp_path,
        ),
        patch(
            "app.workers.document_worker.process_pdf",
            side_effect=simulate_newer_attempt,
        ),
        patch(
            "app.workers.document_worker.SessionLocal",
            new=test_session_factory,
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Temporary processing failure",
        ):
            process_document(document_id)

    db.expire_all()

    job = db.query(IngestionJob).filter(
        IngestionJob.document_id == document_id
    ).one()
    document = db.get(Document, document_id)

    assert job.rq_job_id == new_rq_job_id
    assert job.status == "processing"
    assert job.attempts == 1
    assert document.status == "processing"


def test_failure_callback_handles_database_error(
    worker_records,
):
    document_id = worker_records["document_id"]

    rq_job = SimpleNamespace(
        id=worker_records["rq_job_id"],
        args=(document_id,),
        retries_left=0,
    )

    with patch(
        "app.workers.document_worker.SessionLocal",
        side_effect=RuntimeError("Database unavailable"),
    ):
        # The callback should catch and log the database error.
        mark_document_ingestion_failed(
            rq_job,
            None,
            RuntimeError,
            RuntimeError("Processing failed"),
            None,
        )