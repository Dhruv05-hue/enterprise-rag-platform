import logging
import time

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


logger = logging.getLogger(__name__)


def generate_rag_answer(
    db: Session,
    question: str,
    document_id: int,
    user_id: int,
) -> dict:

    total_start = time.perf_counter()
    response_status = "failed"

    try:
        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        if user_id <= 0:
            raise ValueError("Invalid user ID.")

        document = db.get(Document, document_id)

        if document is None:
            raise LookupError(
                f"Document with ID {document_id} does not exist."
            )

        # Step 1: Hybrid retrieval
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
            response_status = "insufficient_context"

            return {
                "answer": "I couldn't find this information in the provided documents.",
                "citations": [],
                "insufficient_context": True
            }

        # Step 2: Context building
        stage_start = time.perf_counter()

        context = build_context(
            results=retrieved_results,
            document_id=document_id
        )

        context_duration = time.perf_counter() - stage_start

        logger.info(
            "RAG stage completed | stage=context_building | duration_ms=%.2f",
            context_duration * 1000
        )

        # Step 3: Prompt construction
        stage_start = time.perf_counter()

        user_prompt = build_user_prompt(
            question=question,
            context=context
        )

        prompt_duration = time.perf_counter() - stage_start

        logger.info(
            "RAG stage completed | stage=prompt_construction | duration_ms=%.2f",
            prompt_duration * 1000
        )

        # Step 4: LLM generation
        stage_start = time.perf_counter()

        llm_response = generate_structured_response(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt
        )

        llm_duration = time.perf_counter() - stage_start

        logger.info(
            "RAG stage completed | stage=llm_generation | duration_ms=%.2f",
            llm_duration * 1000
        )

        # Step 5: Citation validation
        stage_start = time.perf_counter()

        valid_citations = validate_citations(
            citations=llm_response["citations"],
            retrieved_results=retrieved_results,
            document_id=document_id
        )

        citation_duration = time.perf_counter() - stage_start

        logger.info(
            "RAG stage completed | stage=citation_validation | duration_ms=%.2f | valid_citations=%d",
            citation_duration * 1000,
            len(valid_citations)
        )

        if llm_response["insufficient_context"] or not valid_citations:
            response_status = "insufficient_context"

            return {
                "answer": "I couldn't find this information in the provided documents.",
                "citations": [],
                "insufficient_context": True
            }

        response_status = "success"

        return {
            "answer": llm_response["answer"],
            "citations": valid_citations,
            "insufficient_context": False
        }

    finally:
        total_duration = time.perf_counter() - total_start

        logger.info(
            "RAG service completed | document_id=%s | status=%s | total_duration_ms=%.2f",
            document_id,
            response_status,
            total_duration * 1000
        )