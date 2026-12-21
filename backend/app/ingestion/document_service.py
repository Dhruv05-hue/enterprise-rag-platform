
import hashlib

from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from app.ingestion.embedding_service import generate_embeddings

from app.database.models import (
    Document,
    DocumentPage,
    DocumentChunk
)

from app.ingestion.storage_service import (
    save_document,
    delete_document
)

from app.ingestion.chunking_service import recursive_character_chunking


class DuplicateDocumentError(Exception):
    pass


def create_document(
    db: Session,
    filename: str,
    file_bytes: bytes,
    owner_user_id: int
) -> Document:

    if owner_user_id <= 0:
        raise ValueError("Invalid owner user ID.")

    # Step 1: Generate SHA-256
    file_hash = hashlib.sha256(file_bytes).hexdigest()

    # Step 2: Check for an existing document owned by this user
    statement = select(Document).where(
        Document.sha256 == file_hash,
        Document.ownership_type == "user",
        Document.owner_user_id == owner_user_id
    )

    existing_document = db.execute(
        statement
    ).scalar_one_or_none()

    if existing_document:
        raise DuplicateDocumentError(
            "This document has already been uploaded."
        )

    # Step 3: Save the original PDF to physical storage
    storage_path = save_document(file_bytes)

    try:
        # Step 4: Create a user-owned, restricted document
        new_document = Document(
            filename=filename,
            sha256=file_hash,
            file_size=len(file_bytes),
            status="uploaded",
            storage_path=storage_path,
            ownership_type="user",
            owner_user_id=owner_user_id,
            organization_id=None,
            uploaded_by_user_id=owner_user_id,
            access_scope="restricted"
        )

        db.add(new_document)

        # Generate document ID without committing
        db.flush()

        return new_document

    except Exception:
        # Clean up physical file if document insertion fails.
        # Database rollback remains the caller's responsibility.
        try:
            delete_document(storage_path)
        except OSError:
            pass

        raise


def update_document_status(
    db: Session,
    document: Document,
    status: str
) -> Document:

    document.status = status

    # Send the update without committing
    db.flush()

    return document


def save_document_pages(
    db: Session,
    document_id: int,
    pages: list[dict]
) -> int:

    # Step 1: Find existing page IDs for this document
    existing_page_ids = db.scalars(
        select(DocumentPage.id).where(
            DocumentPage.document_id == document_id
        )
    ).all()

    # Step 2: Delete old chunks belonging to these pages
    if existing_page_ids:
        db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_page_id.in_(
                    existing_page_ids
                )
            )
        )

    # Step 3: Delete the old pages
    db.execute(
        delete(DocumentPage).where(
            DocumentPage.document_id == document_id
        )
    )

    # Step 4: Create new page records
    page_records = []

    for page in pages:

        page_record = DocumentPage(
            document_id=document_id,
            page_number=page["page_number"],
            text=page["text"],
            original_text=page["original_text"],
            extraction_method=page["extraction_method"],
            quality=page["quality"],
            needs_ocr=page["needs_ocr"],
            character_count=page["character_count"]
        )

        page_records.append(page_record)

    # Step 5: Add new pages
    if page_records:
        db.add_all(page_records)

    # Step 6: Flush changes without committing
    db.flush()

    return len(page_records)


def generate_and_save_chunks(
    db: Session,
    document_id: int,
    chunk_size: int = 500,
    chunk_overlap: int = 50
) -> int:

    # Step 1: Retrieve pages belonging to this document
    pages = db.scalars(
        select(DocumentPage)
        .where(DocumentPage.document_id == document_id)
        .order_by(DocumentPage.page_number)
    ).all()

    # Step 2: Generate chunks
    chunk_records = []

    for page in pages:

        chunks = recursive_character_chunking(
            page.text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

        for chunk_index, chunk_text in enumerate(chunks):

            chunk_record = DocumentChunk(
                document_page_id=page.id,
                chunk_index=chunk_index,
                text=chunk_text,
                character_count=len(chunk_text)
            )

            chunk_records.append(chunk_record)

    # Step 3: Insert generated chunks
    if chunk_records:
        db.add_all(chunk_records)

    # Step 4: Flush without committing
    db.flush()

    return len(chunk_records)


def generate_and_save_embeddings(
    db: Session,
    document_id: int
) -> int:

    # Step 1: Fetch all chunks belonging to this document
    chunks = db.scalars(
        select(DocumentChunk)
        .join(
            DocumentPage,
            DocumentChunk.document_page_id == DocumentPage.id
        )
        .where(DocumentPage.document_id == document_id)
        .order_by(
            DocumentPage.page_number,
            DocumentChunk.chunk_index
        )
    ).all()

    if not chunks:
        return 0

    # Step 2: Collect chunk text
    texts = [chunk.text for chunk in chunks]

    # Step 3: Generate embeddings in a batch
    embeddings = generate_embeddings(
        texts,
        text_type="passage"
    )

    # Step 4: Assign embeddings to their chunks
    for chunk, embedding in zip(chunks, embeddings):
        chunk.embedding = embedding

    # Step 5: Flush updates without committing
    db.flush()

    return len(chunks)
