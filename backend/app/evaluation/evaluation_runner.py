from sqlalchemy.orm import Session

from app.retrieval.retrieval_service import semantic_search
from app.retrieval.bm25_service import bm25_search_database
from app.retrieval.rrf_service import reciprocal_rank_fusion
from app.retrieval.reranking_service import rerank_results
from app.evaluation.retrieval_evaluation import (
    precision_at_k,
    recall_at_k,
    mean_reciprocal_rank,
    ndcg_at_k
)
import json
from pathlib import Path
from datetime import datetime, timezone


def run_retrieval_methods(
    db: Session,
    question: str,
    document_id: int,
    top_k: int = 5
) -> dict:

    # Step 1: Dense retrieval
    dense_results = semantic_search(
        db=db,
        question=question,
        document_id=document_id,
        top_k=20
    )

    # Step 2: BM25 retrieval
    sparse_results = bm25_search_database(
        db=db,
        query=question,
        document_id=document_id,
        top_k=20
    )

    # Step 3: Hybrid retrieval using RRF
    fused_results = reciprocal_rank_fusion(
        dense_results=dense_results,
        sparse_results=sparse_results,
        k=60,
        top_k=20
    )

    # Step 4: Cross-Encoder reranking
    reranked_results = rerank_results(
        question=question,
        results=fused_results,
        top_k=top_k
    )

    # Step 5: Collect the top K chunk IDs
    retrieved_results = {
        "dense": [
            result["chunk_id"]
            for result in dense_results[:top_k]
        ],

        "bm25": [
            result["chunk_id"]
            for result in sparse_results[:top_k]
        ],

        "hybrid": [
            result["chunk_id"]
            for result in fused_results[:top_k]
        ],

        "hybrid_reranked": [
            result["chunk_id"]
            for result in reranked_results[:top_k]
        ]
    }

    return retrieved_results

def calculate_metrics(
    retrieved_ids: list[int],
    relevance_by_id: dict[int, int],
    k: int = 5
) -> dict:

    # Convert relevance dictionary into a set of relevant IDs
    relevant_ids = {
        chunk_id
        for chunk_id, relevance in relevance_by_id.items()
        if relevance > 0
    }

    # Calculate Precision
    precision = precision_at_k(
        retrieved_ids=retrieved_ids,
        relevant_ids=relevant_ids,
        k=k
    )

    # Calculate Recall
    recall = recall_at_k(
        retrieved_ids=retrieved_ids,
        relevant_ids=relevant_ids,
        k=k
    )

    # Calculate MRR for a single query
    mrr = mean_reciprocal_rank(
        retrieved_lists=[retrieved_ids],
        relevant_lists=[relevant_ids]
    )

    # Calculate NDCG
    ndcg = ndcg_at_k(
        retrieved_ids=retrieved_ids,
        relevance_by_id=relevance_by_id,
        k=k
    )

    return {
        "precision": precision,
        "recall": recall,
        "mrr": mrr,
        "ndcg": ndcg
    }


def evaluate_dataset(db, dataset, top_k=5):
    methods = ["dense", "bm25", "hybrid", "hybrid_reranked"]

    # Store individual question results
    question_results = []

    # Store metric scores for calculating averages
    metrics_by_method = {
        method: {
            "precision": [],
            "recall": [],
            "mrr": [],
            "ndcg": []
        }
        for method in methods
    }

    for item in dataset:
        document_id = item["document_id"]
        question = item["question"]
        relevance_by_id = item["relevant_chunks"]

        # Run all retrieval methods
        retrieval_results = run_retrieval_methods(
            db=db,
            question=question,
            document_id=document_id,
            top_k=top_k
        )

        # Store this question's details
        question_report = {
            "document_id": document_id,
            "question": question,
            "ground_truth": {
                str(chunk_id): relevance
                for chunk_id, relevance in relevance_by_id.items()
            },
            "methods": {}
        }

        for method in methods:
            retrieved_ids = retrieval_results[method]

            metrics = calculate_metrics(
                retrieved_ids=retrieved_ids,
                relevance_by_id=relevance_by_id,
                k=top_k
            )

            # Save individual method results
            question_report["methods"][method] = {
                "retrieved_chunk_ids": retrieved_ids,
                "metrics": metrics
            }

            # Collect metrics for averages
            for metric_name, score in metrics.items():
                metrics_by_method[method][metric_name].append(score)

        question_results.append(question_report)

    # Calculate average metrics
    average_metrics = {}

    for method in methods:
        average_metrics[method] = {}

        for metric_name, scores in metrics_by_method[method].items():
            average_metrics[method][metric_name] = (
                sum(scores) / len(scores) if scores else 0.0
            )

    return {
        "total_questions": len(dataset),
        "summary": average_metrics,
        "question_results": question_results
    }



def save_evaluation_report(report: dict) -> Path:
    # Get the backend directory
    backend_dir = Path(__file__).resolve().parents[2]

    # Create the evaluation_reports folder
    reports_dir = backend_dir / "evaluation_reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    # Generate a unique filename using the current UTC time
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report_path = reports_dir / f"evaluation_{timestamp}.json"

    # Save the report as formatted JSON
    with open(report_path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, ensure_ascii=False)

    return report_path

