
from app.database.session import SessionLocal
from app.database.models import DocumentPermission
from app.retrieval.hybrid_service import hybrid_search

db = SessionLocal()

# Use a document you have verified contains text chunks
# and embeddings.
USER_ID = 1
DOCUMENT_ID = 10

QUESTION = "What information is available in this document?"

try:
    print("\n1. UNAUTHORIZED HYBRID RETRIEVAL")

    unauthorized_results = hybrid_search(
        db=db,
        question=QUESTION,
        document_id=DOCUMENT_ID,
        user_id=USER_ID,
        final_top_k=5,
    )

    print("Results:", len(unauthorized_results))

    print("\n2. AUTHORIZED HYBRID RETRIEVAL")

    with db.begin_nested():

        permission = DocumentPermission(
            user_id=USER_ID,
            document_id=DOCUMENT_ID,
            permission="read",
            granted_by_user_id=USER_ID,
        )

        db.add(permission)
        db.flush()

        authorized_results = hybrid_search(
            db=db,
            question=QUESTION,
            document_id=DOCUMENT_ID,
            user_id=USER_ID,
            final_top_k=5,
        )

        print("Results:", len(authorized_results))

        if authorized_results:
            print(
                "First retrieved chunk:",
                authorized_results[0]["chunk"][:150]
            )

finally:
    db.rollback()
    db.close()

print("\nTemporary permission rolled back.")
