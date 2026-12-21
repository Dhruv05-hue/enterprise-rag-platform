import json

from app.database.session import SessionLocal
from app.llm.rag_service import generate_rag_answer


def test_rag_service():
    db = SessionLocal()

    try:
        # Test 1: Question with an answer in the document
        question = "How many annual leave days does an employee receive?"

        result = generate_rag_answer(
            db=db,
            question=question,
            document_id=10
        )

        print("\n========== RAG ANSWER ==========")
        print(json.dumps(result, indent=4, ensure_ascii=False))

        # Test 2: Question with no answer in the document
        question = "What is the maternity leave allowance?"

        result = generate_rag_answer(
            db=db,
            question=question,
            document_id=10
        )

        print("\n========== INSUFFICIENT CONTEXT TEST ==========")
        print(json.dumps(result, indent=4, ensure_ascii=False))

    finally:
        db.close()


if __name__ == "__main__":
    test_rag_service()