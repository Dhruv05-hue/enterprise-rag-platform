
from pathlib import Path

from sqlalchemy import select

from app.database.session import SessionLocal
from app.database.models import Document

from app.ingestion.document_pipeline import process_pdf
from app.ingestion.document_service import (
    update_document_status,
    save_document_pages,
    generate_and_save_chunks,
    generate_and_save_embeddings
)
from app.ingestion.storage_service import STORAGE_DIR


DOCUMENT_ID = 8  # Replace with an existing document ID


db = SessionLocal()

try:
    # Step 1: Retrieve the existing document
    document = db.scalar(
        select(Document).where(Document.id == DOCUMENT_ID)
    )

    if document is None:
        raise ValueError("Document not found")

    # Step 2: Mark document as processing
    update_document_status(db, document, "processing")

    # Step 3: Resolve the original PDF path
    pdf_path = STORAGE_DIR / Path(document.storage_path).name

    # Step 4: Extract and preprocess the PDF
    processed_pages = process_pdf(str(pdf_path))

    # Step 5: Replace old pages and dependent chunks
    pages_count = save_document_pages(
        db,
        document.id,
        processed_pages
    )

    # Step 6: Generate new chunks
    chunks_count = generate_and_save_chunks(
        db,
        document.id
    )

    # Step 7: Generate new embeddings
    embeddings_count = generate_and_save_embeddings(
        db,
        document.id
    )

    # Step 8: Commit all processing changes
    update_document_status(db, document, "processed")

    print("Reprocessing successful!")
    print("Pages:", pages_count)
    print("Chunks:", chunks_count)
    print("Embeddings:", embeddings_count)

except Exception as error:
    db.rollback()

    print("Reprocessing failed:", error)

finally:
    db.close()
