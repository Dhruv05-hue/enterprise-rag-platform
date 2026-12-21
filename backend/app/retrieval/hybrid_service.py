
from sqlalchemy.orm import Session

from app.retrieval.retrieval_service import semantic_search
from app.retrieval.bm25_service import bm25_search_database
from app.retrieval.rrf_service import reciprocal_rank_fusion
from app.retrieval.reranking_service import rerank_results


def hybrid_search(
    db: Session,
    question: str,
    document_id: int,
    user_id: int,
    dense_top_k: int = 10,
    sparse_top_k: int = 10,
    final_top_k: int = 5,
) -> list[dict]:

    # Step 1: Perform authorized dense retrieval.
    dense_results = semantic_search(
        db=db,
        question=question,
        document_id=document_id,
        user_id=user_id,
        top_k=dense_top_k,
    )

    # Step 2: Perform authorized sparse retrieval.
    sparse_results = bm25_search_database(
        db=db,
        query=question,
        document_id=document_id,
        user_id=user_id,
        top_k=sparse_top_k,
    )

    # Step 3: Combine dense and sparse results.
    fused_results = reciprocal_rank_fusion(
        dense_results=dense_results,
        sparse_results=sparse_results,
        k=60,
        top_k=final_top_k,
    )

    # Step 4: Rerank the combined results.
    reranked_results = rerank_results(
        question=question,
        results=fused_results,
        top_k=final_top_k,
    )

    return reranked_results
