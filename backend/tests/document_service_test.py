
import hashlib
import uuid
from unittest.mock import MagicMock, patch

import pytest

from app.database.models import Document, User
from app.ingestion import document_service


def create_test_user(db):
    unique_id = uuid.uuid4().hex

    user = User(
        email=f"document-test-{unique_id}@example.com",
        hashed_password="test-only-hash",
        is_active=True,
    )

    db.add(user)
    db.flush()

    return user


# --------------------------------------------------
# create_document() tests
# --------------------------------------------------

def test_create_document_rejects_invalid_owner(test_db_session):
    with pytest.raises(ValueError, match="Invalid owner user ID"):
        document_service.create_document(
            test_db_session,
            "test.pdf",
            b"test content",
            0,
        )


def test_create_document_success(test_db_session):
    db = test_db_session
    user = create_test_user(db)

    file_bytes = b"test PDF content"
    expected_hash = hashlib.sha256(file_bytes).hexdigest()

    with patch.object(
        document_service,
        "save_document",
        return_value="mock/storage/test.pdf",
    ) as mock_save:

        document = document_service.create_document(
            db,
            "test.pdf",
            file_bytes,
            user.id,
        )

    assert document.filename == "test.pdf"
    assert document.sha256 == expected_hash
    assert document.file_size == len(file_bytes)
    assert document.status == "uploaded"
    assert document.storage_path == "mock/storage/test.pdf"
    assert document.ownership_type == "user"
    assert document.owner_user_id == user.id
    assert document.organization_id is None
    assert document.uploaded_by_user_id == user.id
    assert document.access_scope == "restricted"
    assert document.id is not None

    mock_save.assert_called_once_with(file_bytes)


def test_create_document_rejects_duplicate_for_same_user(
    test_db_session,
):
    db = test_db_session
    user = create_test_user(db)

    file_bytes = b"duplicate PDF content"

    with patch.object(
        document_service,
        "save_document",
        return_value="mock/storage/duplicate.pdf",
    ):
        document_service.create_document(
            db,
            "original.pdf",
            file_bytes,
            user.id,
        )

    with patch.object(
        document_service,
        "save_document",
    ) as mock_save:

        with pytest.raises(
            document_service.DuplicateDocumentError,
            match="already been uploaded",
        ):
            document_service.create_document(
                db,
                "duplicate.pdf",
                file_bytes,
                user.id,
            )

    mock_save.assert_not_called()


def test_create_document_allows_same_file_for_different_users(
    test_db_session,
):
    db = test_db_session

    first_user = create_test_user(db)
    second_user = create_test_user(db)

    file_bytes = b"shared PDF content"

    with patch.object(
        document_service,
        "save_document",
        return_value="mock/storage/document.pdf",
    ):
        first_document = document_service.create_document(
            db,
            "document.pdf",
            file_bytes,
            first_user.id,
        )

        second_document = document_service.create_document(
            db,
            "document.pdf",
            file_bytes,
            second_user.id,
        )

    assert first_document.sha256 == second_document.sha256
    assert first_document.owner_user_id == first_user.id
    assert second_document.owner_user_id == second_user.id
    assert first_document.id != second_document.id


def test_create_document_cleans_storage_if_flush_fails(
    test_db_session,
):
    db = test_db_session
    user = create_test_user(db)

    with (
        patch.object(
            document_service,
            "save_document",
            return_value="mock/storage/failure.pdf",
        ),
        patch.object(
            document_service,
            "delete_document",
        ) as mock_delete,
        patch.object(
            db,
            "flush",
            side_effect=RuntimeError("Database insertion failed"),
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Database insertion failed",
        ):
            document_service.create_document(
                db,
                "failure.pdf",
                b"failure content",
                user.id,
            )

    mock_delete.assert_called_once_with(
        "mock/storage/failure.pdf"
    )


def test_create_document_preserves_original_error_if_cleanup_fails(
    test_db_session,
):
    db = test_db_session
    user = create_test_user(db)

    with (
        patch.object(
            document_service,
            "save_document",
            return_value="mock/storage/failure.pdf",
        ),
        patch.object(
            document_service,
            "delete_document",
            side_effect=OSError("Storage cleanup failed"),
        ),
        patch.object(
            db,
            "flush",
            side_effect=RuntimeError("Database insertion failed"),
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Database insertion failed",
        ):
            document_service.create_document(
                db,
                "failure.pdf",
                b"failure content",
                user.id,
            )


# --------------------------------------------------
# update_document_status() tests
# --------------------------------------------------

def test_update_document_status(test_db_session):
    db = test_db_session

    document = Document(
        filename="status-test.pdf",
        sha256=hashlib.sha256(b"status test").hexdigest(),
        file_size=11,
        status="uploaded",
        storage_path="mock/status-test.pdf",
        ownership_type="user",
        owner_user_id=1,
        organization_id=None,
        uploaded_by_user_id=1,
        access_scope="restricted",
    )

    with patch.object(
        db,
        "flush",
    ) as mock_flush:

        result = document_service.update_document_status(
            db,
            document,
            "processing",
        )

    assert result is document
    assert document.status == "processing"
    mock_flush.assert_called_once()



from sqlalchemy import select, func

from app.database.models import DocumentPage, DocumentChunk


def create_test_document(db):
    user = create_test_user(db)

    document = Document(
        filename="pages-test.pdf",
        sha256=hashlib.sha256(
            uuid.uuid4().bytes
        ).hexdigest(),
        file_size=100,
        status="uploaded",
        storage_path="mock/pages-test.pdf",
        ownership_type="user",
        owner_user_id=user.id,
        organization_id=None,
        uploaded_by_user_id=user.id,
        access_scope="restricted",
    )

    db.add(document)
    db.flush()

    return document


def test_save_document_pages_success(test_db_session):
    db = test_db_session
    document = create_test_document(db)

    pages = [
        {
            "page_number": 1,
            "text": "First page text",
            "original_text": "Original first page",
            "extraction_method": "native",
            "quality": "high",
            "needs_ocr": False,
            "character_count": 15,
        },
        {
            "page_number": 2,
            "text": "Second page text",
            "original_text": "Original second page",
            "extraction_method": "ocr",
            "quality": "medium",
            "needs_ocr": True,
            "character_count": 16,
        },
    ]

    result = document_service.save_document_pages(
        db,
        document.id,
        pages,
    )

    assert result == 2

    saved_pages = db.scalars(
        select(DocumentPage)
        .where(DocumentPage.document_id == document.id)
        .order_by(DocumentPage.page_number)
    ).all()

    assert len(saved_pages) == 2
    assert saved_pages[0].text == "First page text"
    assert saved_pages[1].text == "Second page text"
    assert saved_pages[0].extraction_method == "native"
    assert saved_pages[1].needs_ocr is True


def test_save_document_pages_replaces_old_pages_and_chunks(
    test_db_session,
):
    db = test_db_session
    document = create_test_document(db)

    old_page = DocumentPage(
        document_id=document.id,
        page_number=1,
        text="Old page text",
        original_text="Old original text",
        extraction_method="native",
        quality="high",
        needs_ocr=False,
        character_count=13,
    )

    db.add(old_page)
    db.flush()

    old_chunk = DocumentChunk(
        document_page_id=old_page.id,
        chunk_index=0,
        text="Old chunk text",
        character_count=15,
    )

    db.add(old_chunk)
    db.flush()

    result = document_service.save_document_pages(
        db,
        document.id,
        [
            {
                "page_number": 1,
                "text": "New page text",
                "original_text": "New original text",
                "extraction_method": "native",
                "quality": "high",
                "needs_ocr": False,
                "character_count": 13,
            }
        ],
    )

    assert result == 1

    remaining_pages = db.scalars(
        select(DocumentPage).where(
            DocumentPage.document_id == document.id
        )
    ).all()

    remaining_chunks = db.scalars(
        select(DocumentChunk)
        .join(
            DocumentPage,
            DocumentChunk.document_page_id == DocumentPage.id,
        )
        .where(DocumentPage.document_id == document.id)
    ).all()

    assert len(remaining_pages) == 1
    assert remaining_pages[0].text == "New page text"
    assert remaining_pages[0].id != old_page.id
    assert remaining_chunks == []


def test_save_document_pages_empty_list(test_db_session):
    db = test_db_session
    document = create_test_document(db)

    result = document_service.save_document_pages(
        db,
        document.id,
        [],
    )

    assert result == 0

    saved_pages = db.scalars(
        select(DocumentPage).where(
            DocumentPage.document_id == document.id
        )
    ).all()

    assert saved_pages == []



def test_generate_and_save_chunks_success(test_db_session):
    db = test_db_session
    document = create_test_document(db)

    # Insert pages in reverse order to verify page ordering.
    page_two = DocumentPage(
        document_id=document.id,
        page_number=2,
        text="Second page content",
        original_text="Second page content",
        extraction_method="native",
        quality="high",
        needs_ocr=False,
        character_count=20,
    )

    page_one = DocumentPage(
        document_id=document.id,
        page_number=1,
        text="First page content",
        original_text="First page content",
        extraction_method="native",
        quality="high",
        needs_ocr=False,
        character_count=19,
    )

    db.add_all([page_two, page_one])
    db.flush()

    def fake_chunking(text, chunk_size, chunk_overlap):
        return {
            "First page content": [
                "First chunk",
                "Second chunk",
            ],
            "Second page content": [
                "Third chunk",
            ],
        }[text]

    with patch.object(
        document_service,
        "recursive_character_chunking",
        side_effect=fake_chunking,
    ) as mock_chunking:

        result = document_service.generate_and_save_chunks(
            db,
            document.id,
            chunk_size=300,
            chunk_overlap=30,
        )

    assert result == 3

    saved_chunks = db.scalars(
        select(DocumentChunk)
        .join(
            DocumentPage,
            DocumentChunk.document_page_id == DocumentPage.id,
        )
        .where(DocumentPage.document_id == document.id)
        .order_by(
            DocumentPage.page_number,
            DocumentChunk.chunk_index,
        )
    ).all()

    assert len(saved_chunks) == 3

    assert [chunk.text for chunk in saved_chunks] == [
        "First chunk",
        "Second chunk",
        "Third chunk",
    ]

    assert [chunk.chunk_index for chunk in saved_chunks] == [
        0, 1, 0
    ]

    assert [chunk.character_count for chunk in saved_chunks] == [
        11, 12, 11
    ]

    assert mock_chunking.call_count == 2

    mock_chunking.assert_any_call(
        "First page content",
        chunk_size=300,
        chunk_overlap=30,
    )

    mock_chunking.assert_any_call(
        "Second page content",
        chunk_size=300,
        chunk_overlap=30,
    )


def test_generate_and_save_chunks_without_pages(test_db_session):
    db = test_db_session
    document = create_test_document(db)

    result = document_service.generate_and_save_chunks(
        db,
        document.id,
    )

    assert result == 0

    saved_chunks = db.scalars(
        select(DocumentChunk)
        .join(
            DocumentPage,
            DocumentChunk.document_page_id == DocumentPage.id,
        )
        .where(DocumentPage.document_id == document.id)
    ).all()

    assert saved_chunks == []



def test_generate_and_save_embeddings_success(test_db_session):
    db = test_db_session
    document = create_test_document(db)

    page = DocumentPage(
        document_id=document.id,
        page_number=1,
        text="Embedding test page",
        original_text="Embedding test page",
        extraction_method="native",
        quality="high",
        needs_ocr=False,
        character_count=20,
    )

    db.add(page)
    db.flush()

    chunks = [
        DocumentChunk(
            document_page_id=page.id,
            chunk_index=0,
            text="First chunk",
            character_count=11,
        ),
        DocumentChunk(
            document_page_id=page.id,
            chunk_index=1,
            text="Second chunk",
            character_count=12,
        ),
    ]

    db.add_all(chunks)
    db.flush()

    first_embedding = [0.1] * 384
    second_embedding = [0.2] * 384

    with patch.object(
        document_service,
        "generate_embeddings",
        return_value=[
            first_embedding,
            second_embedding,
        ],
    ) as mock_generate:

        result = document_service.generate_and_save_embeddings(
            db,
            document.id,
        )

    assert result == 2

    mock_generate.assert_called_once_with(
        ["First chunk", "Second chunk"],
        text_type="passage",
    )

    db.expire_all()

    saved_chunks = db.scalars(
        select(DocumentChunk)
        .join(
            DocumentPage,
            DocumentChunk.document_page_id == DocumentPage.id,
        )
        .where(DocumentPage.document_id == document.id)
        .order_by(DocumentChunk.chunk_index)
    ).all()

    assert saved_chunks[0].embedding == pytest.approx(
        first_embedding
    )

    assert saved_chunks[1].embedding == pytest.approx(
        second_embedding
    )


def test_generate_and_save_embeddings_without_chunks(
    test_db_session,
):
    db = test_db_session
    document = create_test_document(db)

    with patch.object(
        document_service,
        "generate_embeddings",
    ) as mock_generate:

        result = document_service.generate_and_save_embeddings(
            db,
            document.id,
        )

    assert result == 0
    mock_generate.assert_not_called()



# --------------------------------------------------
# Organization document creation tests
# --------------------------------------------------

def create_test_organization(db):
    from app.database.models import Organization

    unique_id = uuid.uuid4().hex

    organization = Organization(
        name=f"Document Test Organization {unique_id}",
        slug=f"document-test-{unique_id}",
        is_active=True,
    )

    db.add(organization)
    db.flush()

    return organization


def test_create_organization_document_success(test_db_session):
    db = test_db_session

    user = create_test_user(db)
    organization = create_test_organization(db)

    file_bytes = b"organization PDF content"
    expected_hash = hashlib.sha256(file_bytes).hexdigest()

    with patch.object(
        document_service,
        "save_document",
        return_value="mock/storage/org-document.pdf",
    ) as mock_save:

        document = document_service.create_document(
            db=db,
            filename="org-document.pdf",
            file_bytes=file_bytes,
            organization_id=organization.id,
            uploaded_by_user_id=user.id,
        )

    assert document.filename == "org-document.pdf"
    assert document.sha256 == expected_hash
    assert document.file_size == len(file_bytes)
    assert document.status == "uploaded"
    assert document.ownership_type == "organization"
    assert document.owner_user_id is None
    assert document.organization_id == organization.id
    assert document.uploaded_by_user_id == user.id
    assert document.access_scope == "organization"
    assert document.id is not None

    mock_save.assert_called_once_with(file_bytes)


def test_create_organization_document_rejects_duplicate(
    test_db_session,
):
    db = test_db_session

    user = create_test_user(db)
    organization = create_test_organization(db)

    file_bytes = b"duplicate organization PDF"

    with patch.object(
        document_service,
        "save_document",
        return_value="mock/storage/org-original.pdf",
    ):
        document_service.create_document(
            db=db,
            filename="original.pdf",
            file_bytes=file_bytes,
            organization_id=organization.id,
            uploaded_by_user_id=user.id,
        )

    with patch.object(
        document_service,
        "save_document",
    ) as mock_save:

        with pytest.raises(
            document_service.DuplicateDocumentError,
            match="already been uploaded",
        ):
            document_service.create_document(
                db=db,
                filename="duplicate.pdf",
                file_bytes=file_bytes,
                organization_id=organization.id,
                uploaded_by_user_id=user.id,
            )

    mock_save.assert_not_called()


def test_same_document_allowed_in_different_organizations(
    test_db_session,
):
    db = test_db_session

    user = create_test_user(db)

    organization_one = create_test_organization(db)
    organization_two = create_test_organization(db)

    file_bytes = b"shared organization PDF"

    with patch.object(
        document_service,
        "save_document",
        side_effect=[
            "mock/storage/org-one.pdf",
            "mock/storage/org-two.pdf",
        ],
    ):
        first_document = document_service.create_document(
            db=db,
            filename="document.pdf",
            file_bytes=file_bytes,
            organization_id=organization_one.id,
            uploaded_by_user_id=user.id,
        )

        second_document = document_service.create_document(
            db=db,
            filename="document.pdf",
            file_bytes=file_bytes,
            organization_id=organization_two.id,
            uploaded_by_user_id=user.id,
        )

    assert first_document.sha256 == second_document.sha256
    assert first_document.organization_id == organization_one.id
    assert second_document.organization_id == organization_two.id
    assert first_document.id != second_document.id


@pytest.mark.parametrize(
    "owner_user_id,organization_id,uploaded_by_user_id",
    [
        (None, None, None),
        (1, 1, 1),
    ],
)
def test_create_document_rejects_invalid_ownership_combination(
    test_db_session,
    owner_user_id,
    organization_id,
    uploaded_by_user_id,
):
    with pytest.raises(
        ValueError,
        match="Exactly one ownership type",
    ):
        document_service.create_document(
            db=test_db_session,
            filename="invalid.pdf",
            file_bytes=b"invalid content",
            owner_user_id=owner_user_id,
            organization_id=organization_id,
            uploaded_by_user_id=uploaded_by_user_id,
        )


def test_create_organization_document_rejects_invalid_organization_id(
    test_db_session,
):
    with pytest.raises(
        ValueError,
        match="Invalid organization ID",
    ):
        document_service.create_document(
            db=test_db_session,
            filename="invalid.pdf",
            file_bytes=b"invalid content",
            organization_id=0,
            uploaded_by_user_id=1,
        )


@pytest.mark.parametrize(
    "uploader_id",
    [None, 0, -1],
)
def test_create_organization_document_rejects_invalid_uploader(
    test_db_session,
    uploader_id,
):
    with pytest.raises(
        ValueError,
        match="Invalid uploader user ID",
    ):
        document_service.create_document(
            db=test_db_session,
            filename="invalid.pdf",
            file_bytes=b"invalid content",
            organization_id=1,
            uploaded_by_user_id=uploader_id,
        )


def test_organization_document_cleans_storage_if_flush_fails(
    test_db_session,
):
    db = test_db_session

    user = create_test_user(db)
    organization = create_test_organization(db)

    with (
        patch.object(
            document_service,
            "save_document",
            return_value="mock/storage/org-failure.pdf",
        ),
        patch.object(
            document_service,
            "delete_document",
        ) as mock_delete,
        patch.object(
            db,
            "flush",
            side_effect=RuntimeError("Database insertion failed"),
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Database insertion failed",
        ):
            document_service.create_document(
                db=db,
                filename="failure.pdf",
                file_bytes=b"failure content",
                organization_id=organization.id,
                uploaded_by_user_id=user.id,
            )

    mock_delete.assert_called_once_with(
        "mock/storage/org-failure.pdf"
    )
