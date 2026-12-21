
import math

def precision_at_k(
    retrieved_ids: list[int],
    relevant_ids: set[int],
    k: int
) -> float:

    if k <= 0:
        raise ValueError("k must be greater than 0")

    if not retrieved_ids:
        return 0.0

    top_k_results = retrieved_ids[:k]

    relevant_retrieved = sum(
        1 for chunk_id in top_k_results
        if chunk_id in relevant_ids
    )

    return relevant_retrieved / len(top_k_results)


def recall_at_k(
    retrieved_ids: list[int],
    relevant_ids: set[int],
    k: int
) -> float:

    if k <= 0:
        raise ValueError("k must be greater than 0")

    if not relevant_ids:
        return 0.0

    top_k_results = retrieved_ids[:k]

    relevant_retrieved = sum(
        1 for chunk_id in top_k_results
        if chunk_id in relevant_ids
    )

    return relevant_retrieved / len(relevant_ids)



def mean_reciprocal_rank(
    retrieved_lists: list[list[int]],
    relevant_lists: list[set[int]]
) -> float:

    if len(retrieved_lists) != len(relevant_lists):
        raise ValueError(
            "Each query must have a corresponding relevant ID set"
        )

    if not retrieved_lists:
        return 0.0

    reciprocal_ranks = []

    for retrieved_ids, relevant_ids in zip(
        retrieved_lists, relevant_lists
    ):

        reciprocal_rank = 0.0

        for rank, chunk_id in enumerate(retrieved_ids, start=1):

            if chunk_id in relevant_ids:
                reciprocal_rank = 1 / rank
                break

        reciprocal_ranks.append(reciprocal_rank)

    return sum(reciprocal_ranks) / len(reciprocal_ranks)



import math


def dcg_at_k(relevance_scores: list[int], k: int) -> float:

    if k <= 0:
        raise ValueError("k must be greater than 0")

    top_k_scores = relevance_scores[:k]

    dcg = 0.0

    for rank, relevance in enumerate(top_k_scores, start=1):

        gain = (2 ** relevance) - 1

        discount = math.log2(rank + 1)

        dcg += gain / discount

    return dcg


def ndcg_at_k(
    retrieved_ids: list[int],
    relevance_by_id: dict[int, int],
    k: int
) -> float:

    if k <= 0:
        raise ValueError("k must be greater than 0")

    if not retrieved_ids:
        return 0.0

    # Get relevance scores in retrieval order
    relevance_scores = [
        relevance_by_id.get(chunk_id, 0)
        for chunk_id in retrieved_ids[:k]
    ]

    # Calculate DCG
    dcg = dcg_at_k(relevance_scores, k)

    # Calculate ideal relevance ordering
    ideal_scores = sorted(
        relevance_by_id.values(),
        reverse=True
    )[:k]

    # Calculate IDCG
    idcg = dcg_at_k(ideal_scores, k)

    if idcg == 0:
        return 0.0

    return dcg / idcg

