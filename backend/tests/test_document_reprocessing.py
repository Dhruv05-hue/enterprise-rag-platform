
from pathlib import Path
import traceback

from sqlalchemy import select, func

from app.database.session import SessionLocal
from app.database.models import Document, DocumentPage, DocumentChunk

from app.ingestion.document_service import (
    update_document_status,
    save_document_pages,
    generate_and_save_chunks,
    generate_and_save_embeddings,
)

from app.ingestion.pdf_extractor import extract_pdf
from app.ingestion.preprocessing_service import preprocess_pages


DOCUMENT_ID = 10


def main():
    db = SessionLocal()
    document = None

    try:
        # 1. Retrieve the existing document
        document = db.scalar(
            select(Document).where(Document.id == DOCUMENT_ID)
        )

        if document is None:
            print(f"Document ID {DOCUMENT_ID} not found.")
            return

        print("Document found:", document.filename)
        print("Current status:", document.status)

        # 2. Construct the absolute PDF path
        PROJECT_ROOT = Path(__file__).resolve().parents[1]

        pdf_path = PROJECT_ROOT / "storage" / document.storage_path

        if not pdf_path.exists():
            raise FileNotFoundError(
                f"PDF not found at: {pdf_path}"
            )

        print("\nPDF exists:", pdf_path.exists())
        print("PDF path:", pdf_path)

        # 3. Mark document as processing
        update_document_status(db, document, "processing")

        print("\nDocument status updated to processing.")

        # 4. Extract PDF text
        extracted_pages = extract_pdf(str(pdf_path))

        print("\nPDF extraction completed.")
        print("Pages extracted:", len(extracted_pages))

        # 5. Preprocess pages
        processed_pages = preprocess_pages(extracted_pages)

        print("\nPage preprocessing completed.")

        for page in processed_pages:
            print(
                f"Page {page['page_number']}: "
                f"{len(page['text'])} characters"
            )

        # 6. Replace existing pages
        pages_saved = save_document_pages(
            db=db,
            document_id=DOCUMENT_ID,
            pages=processed_pages
        )

        print("\nPages saved:", pages_saved)

        # 7. Generate chunks
        chunks_generated = generate_and_save_chunks(
            db=db,
            document_id=DOCUMENT_ID,
            chunk_size=500,
            chunk_overlap=50
        )

        print("Chunks generated:", chunks_generated)

        # 8. Generate embeddings
        embeddings_generated = generate_and_save_embeddings(
            db=db,
            document_id=DOCUMENT_ID
        )

        print("Embeddings generated:", embeddings_generated)

        # 9. Mark document as processed
        update_document_status(db, document, "processed")

        print("\nDocument successfully reprocessed!")

        # 10. Verify database counts
        total_pages = db.scalar(
            select(func.count())
            .select_from(DocumentPage)
            .where(DocumentPage.document_id == DOCUMENT_ID)
        )

        total_chunks = db.scalar(
            select(func.count())
            .select_from(DocumentChunk)
            .join(
                DocumentPage,
                DocumentChunk.document_page_id == DocumentPage.id
            )
            .where(DocumentPage.document_id == DOCUMENT_ID)
        )

        embedded_chunks = db.scalar(
            select(func.count())
            .select_from(DocumentChunk)
            .join(
                DocumentPage,
                DocumentChunk.document_page_id == DocumentPage.id
            )
            .where(
                DocumentPage.document_id == DOCUMENT_ID,
                DocumentChunk.embedding.is_not(None)
            )
        )

        print("\n========== FINAL VERIFICATION ==========")
        print("Document ID:", document.id)
        print("Document status:", document.status)
        print("Total pages:", total_pages)
        print("Total chunks:", total_chunks)
        print("Chunks with embeddings:", embedded_chunks)
        print("========================================")

    except Exception as error:
        db.rollback()

        print("\nReprocessing failed!")
        print("Error:", error)

        traceback.print_exc()

        # Mark the document as failed
        try:
            document = db.scalar(
                select(Document).where(Document.id == DOCUMENT_ID)
            )

            if document is not None:
                update_document_status(db, document, "failed")
                print("\nDocument status updated to failed.")

        except Exception:
            db.rollback()
            print("Could not update document status.")
            traceback.print_exc()

    finally:
        db.close()


if __name__ == "__main__":
    main()
