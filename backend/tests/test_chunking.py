from sqlalchemy import select
from app.database.session import SessionLocal
from app.database.models import DocumentChunk, DocumentPage

db = SessionLocal()

try:
    statement = (
        select(
            DocumentPage.page_number,
            DocumentChunk.id,
            DocumentChunk.chunk_index,
            DocumentChunk.text,
            DocumentChunk.character_count
        )
        .join(
            DocumentChunk,
            DocumentChunk.document_page_id == DocumentPage.id
        )
        .where(DocumentPage.document_id == 10)
        .order_by(
            DocumentPage.page_number,
            DocumentChunk.chunk_index
        )
    )

    results = db.execute(statement).all()

    for page_number, chunk_id, chunk_index, text, count in results:
        print("\n" + "=" * 80)
        print(f"Page: {page_number} | Chunk ID: {chunk_id}")
        print(f"Chunk index: {chunk_index} | Characters: {count}")
        print("-" * 80)
        print(text)

finally:
    db.close()