
from sqlalchemy.orm import Session

from app.database.models import Document
from app.retrieval.hybrid_service import hybrid_search
from app.retrieval.context_builder import build_context

from app.llm.prompt_builder import (
    SYSTEM_PROMPT,
    build_user_prompt
)

from app.llm.llm_service import generate_structured_response
from app.llm.citation_validator import validate_citations


def generate_rag_answer(
    db: Session,
    question: str,
    document_id: int,
    user_id: int,
) -> dict:

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if user_id <= 0:
        raise ValueError("Invalid user ID.")

    document = db.get(Document, document_id)

    if document is None:
        raise LookupError(
            f"Document with ID {document_id} does not exist."
        )

    # Step 1: Retrieve authorized relevant chunks.
    retrieved_results = hybrid_search(
        db=db,
        question=question,
        document_id=document_id,
        user_id=user_id,
        dense_top_k=10,
        sparse_top_k=10,
        final_top_k=5
    )

    if not retrieved_results:
        return {
            "answer": "I couldn't find this information in the provided documents.",
            "citations": [],
            "insufficient_context": True
        }

    # Step 2: Build context.
    context = build_context(
        results=retrieved_results,
        document_id=document_id
    )

    # Step 3: Build prompt.
    user_prompt = build_user_prompt(
        question=question,
        context=context
    )

    # Step 4: Generate structured response.
    llm_response = generate_structured_response(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt
    )

    # Step 5: Validate citations.
    valid_citations = validate_citations(
        citations=llm_response["citations"],
        retrieved_results=retrieved_results,
        document_id=document_id
    )

    if llm_response["insufficient_context"] or not valid_citations:
        return {
            "answer": "I couldn't find this information in the provided documents.",
            "citations": [],
            "insufficient_context": True
        }

    return {
        "answer": llm_response["answer"],
        "citations": valid_citations,
        "insufficient_context": False
    }
