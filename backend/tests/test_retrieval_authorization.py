
from app.database.session import SessionLocal

from app.retrieval.retrieval_service import semantic_search
from app.retrieval.bm25_service import bm25_search_database


db = SessionLocal()

try:
    user_id = 1
    document_id = 2
    question = "What information is available in this document?"

    # Test 1: Dense retrieval.
    dense_results = semantic_search(
        db=db,
        question=question,
        document_id=document_id,
        user_id=user_id,
        top_k=5,
    )

    # Test 2: BM25 retrieval.
    sparse_results = bm25_search_database(
        db=db,
        query=question,
        document_id=document_id,
        user_id=user_id,
        top_k=5,
    )

    print("\nUNAUTHORIZED RETRIEVAL TEST")

    print("Dense chunks retrieved:", len(dense_results))
    print("BM25 chunks retrieved:", len(sparse_results))

    print(
        "Dense retrieval blocked:",
        len(dense_results) == 0,
    )

    print(
        "BM25 retrieval blocked:",
        len(sparse_results) == 0,
    )

finally:
    db.close()
