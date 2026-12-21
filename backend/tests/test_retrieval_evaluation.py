from app.evaluation.retrieval_evaluation import (
    precision_at_k,
    recall_at_k,
    mean_reciprocal_rank,
    ndcg_at_k
)

retrieved_ids = [37, 40, 36, 42, 45]

relevant_ids = {36, 37}

retrieved_lists = [
    [37, 40, 36],
    [40, 45, 36],
    [50, 51, 52]
]

relevant_lists = [
    {36, 37},
    {36},
    {60}
]


precision = precision_at_k(
    retrieved_ids,
    relevant_ids,
    k=3
)

recall = recall_at_k(
    retrieved_ids,
    relevant_ids,
    k=3
)

mrr = mean_reciprocal_rank(
    retrieved_lists,
    relevant_lists
)

retrieved_ids = [37, 40, 36, 42]

relevance_by_id = {
    36: 3,
    37: 2,
    40: 0,
    42: 1
}

score = ndcg_at_k(
    retrieved_ids=retrieved_ids,
    relevance_by_id=relevance_by_id,
    k=4
)

print("Precision@3:", precision)
print("Recall@3:", recall)
print("MRR:", mrr)
print("NDCG@4:", score)