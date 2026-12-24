
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
import hashlib
from groq import RateLimitError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Document
from app.security.authorization_query import (
    get_authorized_document_condition,
)
from app.retrieval.hybrid_service import hybrid_search
from app.retrieval.retrieval_service import semantic_search
from app.retrieval.bm25_service import bm25_search_database
from app.retrieval.rrf_service import reciprocal_rank_fusion
from app.retrieval.reranking_service import rerank_results

from app.retrieval.context_builder import build_context

from app.llm.llm_service import generate_structured_response
from app.llm.prompt_builder import SYSTEM_PROMPT, build_user_prompt
from app.llm.citation_validator import validate_citations

from app.evaluation.retrieval_evaluation import (
    precision_at_k,
    recall_at_k,
    mean_reciprocal_rank,
    ndcg_at_k,
)

from app.evaluation.generation_evaluation import (
    context_precision,
    context_recall,
    faithfulness,
    answer_relevancy,
)

logger = logging.getLogger(__name__)

REPORT_DIRECTORY = (
    Path(__file__).resolve().parents[2] / "evaluation_reports"
)



CHECKPOINT_PATH = REPORT_DIRECTORY / "unified_evaluation_checkpoint.json"


def get_dataset_fingerprint(dataset: list[dict]) -> str:
    """Generate an identifier for the exact evaluation dataset."""

    serialized = json.dumps(
        dataset,
        sort_keys=True,
        ensure_ascii=False,
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def save_checkpoint(checkpoint: dict) -> None:
    """Persist evaluation progress to disk."""

    REPORT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = CHECKPOINT_PATH.with_suffix(".tmp")

    with open(
        temporary_path,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            checkpoint,
            file,
            indent=4,
            ensure_ascii=False,
        )

    temporary_path.replace(CHECKPOINT_PATH)


def load_checkpoint() -> dict | None:
    """Load an existing evaluation checkpoint."""

    if not CHECKPOINT_PATH.exists():
        return None

    with open(
        CHECKPOINT_PATH,
        "r",
        encoding="utf-8",
    ) as file:
        return json.load(file)




def validate_evaluation_access(
    db: Session,
    dataset: list[dict],
    user_id: int,
) -> None:
    """
    Ensure the evaluation user can read every document
    before performing retrieval or generation.
    """

    if user_id <= 0:
        raise ValueError("user_id must be positive.")

    document_ids = {
        item["document_id"]
        for item in dataset
    }

    for document_id in document_ids:

        authorized_document = db.scalar(
            select(Document.id).where(
                Document.id == document_id,
                get_authorized_document_condition(
                    user_id=user_id,
                    required_permission="read",
                ),
            )
        )

        if authorized_document is None:
            raise PermissionError(
                f"User {user_id} is not authorized "
                f"to evaluate document {document_id}."
            )


def run_retrieval_methods(
    db: Session,
    question: str,
    document_id: int,
    user_id: int,
    top_k: int = 5,
) -> dict:
    """
    Execute Dense, BM25, Hybrid RRF and Hybrid Reranking.
    All retrieval methods enforce document authorization.
    """

    dense_results = semantic_search(
        db=db,
        question=question,
        document_id=document_id,
        user_id=user_id,
        top_k=20,
    )

    bm25_results = bm25_search_database(
        db=db,
        query=question,
        document_id=document_id,
        user_id=user_id,
        top_k=20,
    )

    hybrid_results = reciprocal_rank_fusion(
        dense_results,
        bm25_results,
        k=60,
        top_k=20,
    )

    hybrid_reranked_results = rerank_results(
        question=question,
        results=hybrid_results,
        top_k=top_k,
    )

    return {
        "dense": dense_results,
        "bm25": bm25_results,
        "hybrid": hybrid_results,
        "hybrid_reranked": hybrid_reranked_results,
    }


def generate_evaluation_answer(
    question: str,
    retrieved_results: list[dict],
    document_id: int,
) -> dict:
    """
    Generate an answer from the same reranked context
    used for generation evaluation.
    """

    context = build_context(
        retrieved_results,
        document_id,
    )

    user_prompt = build_user_prompt(
        question,
        context,
    )

    raw_response = generate_structured_response(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
    )

    answer = raw_response.get("answer", "")
    citations = raw_response.get("citations", [])

    valid_citations = validate_citations(
        citations=citations,
        retrieved_results=retrieved_results,
        document_id=document_id,
    )

    insufficient_context = (
        raw_response.get("insufficient_context", False)
        or not valid_citations
    )

    if insufficient_context:
        answer = (
            "I couldn't find this information "
            "in the provided documents."
        )

    return {
        "answer": answer,
        "context": context,
        "citations": valid_citations,
        "insufficient_context": insufficient_context,
    }



def evaluate_dataset(
    db: Session,
    dataset: list[dict],
    user_id: int,
    top_k: int = 5,
    resume: bool = True,
) -> dict:
    """
    Unified retrieval and generation evaluation.

    Features:
    - Authorization preflight
    - Per-question checkpointing
    - Automatic resume
    - Graceful Groq rate-limit handling
    """

    if not dataset:
        raise ValueError("Evaluation dataset is empty.")

    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    validate_evaluation_access(
        db=db,
        dataset=dataset,
        user_id=user_id,
    )

    fingerprint = get_dataset_fingerprint(dataset)

    question_results = []

    if resume:
        checkpoint = load_checkpoint()

        if checkpoint is not None:

            if (
                checkpoint.get("dataset_fingerprint") != fingerprint
                or checkpoint.get("user_id") != user_id
                or checkpoint.get("top_k") != top_k
            ):
                raise ValueError(
                    "Existing checkpoint belongs to a different "
                    "dataset, user or top_k configuration. "
                    "Archive or remove it before starting a new evaluation."
                )

            question_results = checkpoint.get(
                "question_results",
                [],
            )

            print(
                f"Resuming evaluation: "
                f"{len(question_results)} questions already completed."
            )

    completed_indices = {
        item["dataset_index"]
        for item in question_results
    }

    report = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "user_id": user_id,
        "total_questions": len(dataset),
        "completed_questions": len(question_results),
        "status": "running",
        "retrieval": {},
        "generation": {},
        "question_results": question_results,
    }

    retrieval_methods = [
        "dense",
        "bm25",
        "hybrid",
        "hybrid_reranked",
    ]

    retrieval_scores = {
        method: {
            "precision": [],
            "recall": [],
            "mrr": [],
            "ndcg": [],
        }
        for method in retrieval_methods
    }

    generation_scores = {
        "context_precision": [],
        "context_recall": [],
        "faithfulness": [],
        "answer_relevancy": [],
    }

    def rebuild_aggregates():

            # Reset aggregates before rebuilding them from completed questions.
        for method in retrieval_methods:
            for metric in retrieval_scores[method]:
                retrieval_scores[method][metric].clear()

        for metric in generation_scores:
            generation_scores[metric].clear()

        for result in question_results:

            for method in retrieval_methods:

                metrics = result["retrieval"][method]

                for metric, score in metrics.items():
                    retrieval_scores[method][metric].append(score)

            for metric, score in result["generation"].items():
                generation_scores[metric].append(score)

        report["retrieval"] = {
            method: {
                metric: (
                    sum(scores) / len(scores)
                    if scores else 0.0
                )
                for metric, scores in metrics.items()
            }
            for method, metrics in retrieval_scores.items()
        }

        report["generation"] = {
            metric: (
                sum(scores) / len(scores)
                if scores else 0.0
            )
            for metric, scores in generation_scores.items()
        }

        report["completed_questions"] = len(question_results)

    for index, item in enumerate(dataset, start=1):

        if index in completed_indices:
            continue

        question = item["question"]
        document_id = item["document_id"]
        relevant_chunks = {
        int(chunk_id): int(relevance)
        for chunk_id, relevance in item["relevant_chunks"].items()
        }
        reference_answer = item["reference_answer"]

        print(
            f"\nEvaluating question {index}/{len(dataset)}"
        )

        try:

            retrieval_results = run_retrieval_methods(
                db=db,
                question=question,
                document_id=document_id,
                user_id=user_id,
                top_k=top_k,
            )

            question_report = {
                "dataset_index": index,
                "question": question,
                "document_id": document_id,
                "retrieval": {},
            }

            for method, results in retrieval_results.items():

                retrieved_ids = [
                    result["chunk_id"]
                    for result in results
                ]

                relevant_ids = {
                    chunk_id
                    for chunk_id, relevance in relevant_chunks.items()
                    if relevance > 0
                }

                metrics = {
                    "precision": precision_at_k(
                        retrieved_ids,
                        relevant_chunks,
                        top_k,
                    ),
                    "recall": recall_at_k(
                        retrieved_ids,
                        relevant_chunks,
                        top_k,
                    ),
                    "mrr": mean_reciprocal_rank(
                        [retrieved_ids],
                        [relevant_ids],
                    ),
                    "ndcg": ndcg_at_k(
                        retrieved_ids,
                        relevant_chunks,
                        top_k,
                    ),
                }

                question_report["retrieval"][method] = metrics

            generation_results = generate_evaluation_answer(
                question=question,
                retrieved_results=retrieval_results[
                    "hybrid_reranked"
                ],
                document_id=document_id,
            )

            retrieved_ids = [
                result["chunk_id"]
                for result in retrieval_results["hybrid_reranked"]
            ]

            generation_metrics = {
                "context_precision": context_precision(
                    retrieved_ids,
                    relevant_chunks,
                    top_k,
                ),
                "context_recall": context_recall(
                    reference_answer,
                    generation_results["context"],
                ),
                "faithfulness": (
                    faithfulness(
                        generation_results["answer"],
                        generation_results["context"],
                    )
                    if not generation_results["insufficient_context"]
                    else 0.0
                ),
                "answer_relevancy": (
                    answer_relevancy(
                        question,
                        generation_results["answer"],
                    )
                    if not generation_results["insufficient_context"]
                    else 0.0
                ),
            }

            question_report["generation"] = generation_metrics

            question_report["answer"] = (
                generation_results["answer"]
            )

            question_report["citations"] = (
                generation_results["citations"]
            )

            question_report["insufficient_context"] = (
                generation_results["insufficient_context"]
            )

            # Mark this question complete only after all metrics finish.
            question_results.append(question_report)

            rebuild_aggregates()

            checkpoint = {
                "dataset_fingerprint": fingerprint,
                "user_id": user_id,
                "top_k": top_k,
                "question_results": question_results,
            }

            save_checkpoint(checkpoint)

            print(
                f"Question {index} completed. "
                f"Checkpoint saved."
            )

        except RateLimitError as error:

            rebuild_aggregates()

            report["status"] = "paused_rate_limit"
            report["rate_limit_message"] = str(error)

            save_checkpoint({
                "dataset_fingerprint": fingerprint,
                "user_id": user_id,
                "top_k": top_k,
                "question_results": question_results,
            })

            print(
                "\nGroq rate limit reached. "
                "Evaluation paused safely."
            )

            print(
                f"Completed questions: {len(question_results)}"
                f"/{len(dataset)}"
            )

            return report

    rebuild_aggregates()

    report["status"] = "completed"

    # Keep the checkpoint after completion so the report
    # can be inspected or resumed without repeating work.
    save_checkpoint({
        "dataset_fingerprint": fingerprint,
        "user_id": user_id,
        "top_k": top_k,
        "question_results": question_results,
    })

    return report


def save_evaluation_report(report: dict) -> Path:
    """
    Save evaluation results as a timestamped JSON file.
    """

    REPORT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    report_path = (
        REPORT_DIRECTORY /
        f"unified_evaluation_{timestamp}.json"
    )

    with open(
        report_path,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
        )

    return report_path
