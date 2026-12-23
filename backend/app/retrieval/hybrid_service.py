import logging
import time

from sqlalchemy.orm import Session

from app.retrieval.retrieval_service import semantic_search
from app.retrieval.bm25_service import bm25_search_database
from app.retrieval.rrf_service import reciprocal_rank_fusion
from app.retrieval.reranking_service import rerank_results


logger = logging.getLogger(__name__)


def hybrid_search(
    db: Session,
    question: str,
    document_id: int,
    user_id: int,
    dense_top_k: int = 10,
    sparse_top_k: int = 10,
    final_top_k: int = 5,
) -> list[dict]:

    # Step 1: Dense retrieval
    start_time = time.perf_counter()

    dense_results = semantic_search(
        db=db,
        question=question,
        document_id=document_id,
        user_id=user_id,
        top_k=dense_top_k,
    )

    dense_duration = time.perf_counter() - start_time

    logger.info(
        "RAG stage completed | stage=dense_retrieval | duration_ms=%.2f | results=%d",
        dense_duration * 1000,
        len(dense_results)
    )

    # Step 2: Sparse retrieval (BM25)
    start_time = time.perf_counter()

    sparse_results = bm25_search_database(
        db=db,
        query=question,
        document_id=document_id,
        user_id=user_id,
        top_k=sparse_top_k,
    )

    sparse_duration = time.perf_counter() - start_time

    logger.info(
        "RAG stage completed | stage=bm25_retrieval | duration_ms=%.2f | results=%d",
        sparse_duration * 1000,
        len(sparse_results)
    )

    # Step 3: Reciprocal Rank Fusion
    start_time = time.perf_counter()

    fused_results = reciprocal_rank_fusion(
        dense_results=dense_results,
        sparse_results=sparse_results,
        k=60,
        top_k=final_top_k,
    )

    rrf_duration = time.perf_counter() - start_time

    logger.info(
        "RAG stage completed | stage=rrf_fusion | duration_ms=%.2f | results=%d",
        rrf_duration * 1000,
        len(fused_results)
    )

    # Step 4: CrossEncoder reranking
    start_time = time.perf_counter()

    reranked_results = rerank_results(
        question=question,
        results=fused_results,
        top_k=final_top_k,
    )

    reranking_duration = time.perf_counter() - start_time

    logger.info(
        "RAG stage completed | stage=cross_encoder_reranking | duration_ms=%.2f | results=%d",
        reranking_duration * 1000,
        len(reranked_results)
    )

    return reranked_results