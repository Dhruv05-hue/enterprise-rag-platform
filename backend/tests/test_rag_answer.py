
from app.database.session import SessionLocal

from app.retrieval.hybrid_service import hybrid_search
from app.retrieval.context_builder import build_context

from app.llm.prompt_builder import (
    SYSTEM_PROMPT,
    build_user_prompt
)

from app.llm.llm_service import generate_response


def run_test(db, question, document_id):

    print("\n" + "=" * 70)
    print("QUESTION:", question)
    print("=" * 70)

    # Step 1: Retrieve relevant chunks
    results = hybrid_search(
        db=db,
        question=question,
        document_id=document_id,
        dense_top_k=10,
        sparse_top_k=10,
        final_top_k=5
    )

    if not results:
        print("\nNo relevant chunks retrieved.")
        return

    # Step 2: Build context
    context = build_context(
        results=results,
        document_id=document_id
    )

    # Step 3: Build prompt
    user_prompt = build_user_prompt(
        question=question,
        context=context
    )

    # Step 4: Generate answer
    answer = generate_response(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt
    )

    print("\nRETRIEVED CHUNKS:")

    for result in results:
        print(
            f"Chunk ID: {result['chunk_id']} | "
            f"Page: {result.get('page_number')}"
        )

    print("\nGENERATED ANSWER:")
    print(answer)


def main():

    db = SessionLocal()

    document_id = 10

    questions = [
        "How many days in advance must annual leave "
        "be requested, and how long does the manager "
        "have to respond?",

        "What is the company's maternity leave allowance?"
    ]

    try:
        for question in questions:
            run_test(
                db=db,
                question=question,
                document_id=document_id
            )

    finally:
        db.close()


if __name__ == "__main__":
    main()
