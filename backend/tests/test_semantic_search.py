
from app.database.session import SessionLocal
from app.retrieval.retrieval_service import semantic_search

db = SessionLocal()

try:
    results = semantic_search(
        db=db,
        question="What is this document about?",
        document_id=8,
        top_k=5
    )

    for rank, result in enumerate(results, start=1):
        chunk, page_number, distance = result

        print(f"\nRank: {rank}")
        print(f"Page: {page_number}")
        print(f"Distance: {distance:.4f}")
        print(f"Chunk: {chunk.text[:300]}")

finally:
    db.close()
