
from app.database.session import SessionLocal
from app.retrieval.bm25_service import bm25_search_database

DOCUMENT_ID = 9

db = SessionLocal()

try:
    results = bm25_search_database(
        db=db,
        query="What is the programme completion and class obtained?",
        document_id=DOCUMENT_ID,
        top_k=5
    )
    

    print("Total results:", len(results))
    from app.retrieval.bm25_service import tokenize_text

    print("\nQuery tokens:")
    print(tokenize_text(
        "What is the programme completion and class obtained?"
    ))

    for rank, result in enumerate(results, start=1):

        print(f"\nRank {rank}")
        print("Chunk ID:", result["chunk_id"])
        print("BM25 Score:", result["score"])
        print("Text:", result["chunk"][:300])

finally:
    db.close()
