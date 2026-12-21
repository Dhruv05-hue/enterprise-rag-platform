
from app.database.session import SessionLocal
from app.database.models import DocumentPermission

from app.retrieval.retrieval_service import semantic_search
from app.retrieval.bm25_service import bm25_search_database


db = SessionLocal()

try:
    with db.begin_nested():

        # Temporarily grant read permission.
        permission = DocumentPermission(
            user_id=1,
            document_id=9,
            permission="read",
            granted_by_user_id=1,
        )

        db.add(permission)
        db.flush()

        question = "What information is available in this document?"

        # Test dense retrieval.
        dense_results = semantic_search(
            db=db,
            question=question,
            document_id=9,
            user_id=1,
            top_k=5,
        )

        # Test BM25 retrieval.
        sparse_results = bm25_search_database(
            db=db,
            query=question,
            document_id=9,
            user_id=1,
            top_k=5,
        )

        print("\nAUTHORIZED RETRIEVAL TEST")

        print("Dense chunks retrieved:", len(dense_results))
        print("BM25 chunks retrieved:", len(sparse_results))

        print("Dense retrieval allowed:", len(dense_results) > 0)
        print("BM25 retrieval allowed:", len(sparse_results) > 0)

finally:
    db.rollback()
    db.close()

print("\nTemporary permission rolled back.")
