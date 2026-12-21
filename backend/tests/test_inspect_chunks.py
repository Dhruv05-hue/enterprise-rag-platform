
from sqlalchemy import select

from app.database.session import SessionLocal
from app.database.models import DocumentChunk, DocumentPage

db = SessionLocal()

try:
    statement = (
        select(
            DocumentChunk.id,
            DocumentPage.page_number,
            DocumentChunk.chunk_index,
            DocumentChunk.character_count,
            DocumentChunk.text
        )
        .join(
            DocumentPage,
            DocumentChunk.document_page_id == DocumentPage.id
        )
        .where(DocumentPage.document_id == 8)
        .order_by(
            DocumentPage.page_number,
            DocumentChunk.chunk_index
        )
    )

    chunks = db.execute(statement).all()

    for chunk in chunks:
        print("\n" + "=" * 70)
        print(f"Chunk ID: {chunk.id}")
        print(f"Page: {chunk.page_number}")
        print(f"Chunk Index: {chunk.chunk_index}")
        print(f"Characters: {chunk.character_count}")
        print(f"Text:\n{chunk.text}")

finally:
    db.close()
