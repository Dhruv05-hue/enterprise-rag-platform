
from sentence_transformers import CrossEncoder


MODEL_NAME = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"

# Load the reranking model once when this module is imported.
reranker_model = CrossEncoder(
    MODEL_NAME,
    device="cpu"
)


def rerank_results(
    question: str,
    results: list[dict],
    top_k: int = 5
) -> list[dict]:

    if not question or not question.strip():
        raise ValueError("Question cannot be empty")

    if top_k <= 0:
        raise ValueError("top_k must be greater than 0")

    if not results:
        return []

    # Prepare question-chunk pairs
    pairs = [
        [question, result["chunk"]]
        for result in results
    ]

    # Calculate relevance scores
    scores = reranker_model.predict(
        pairs,
        batch_size=16,
        show_progress_bar=True
    )

    # Attach scores to the original results
    reranked_results = []

    for result, score in zip(results, scores):
        reranked_result = result.copy()
        reranked_result["rerank_score"] = float(score)

        reranked_results.append(reranked_result)

    # Sort by reranking score
    reranked_results.sort(
        key=lambda item: item["rerank_score"],
        reverse=True
    )

    return reranked_results[:top_k]
