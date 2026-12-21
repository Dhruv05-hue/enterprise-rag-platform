
def reciprocal_rank_fusion(
    dense_results: list[dict],
    sparse_results: list[dict],
    k: int = 60,
    top_k: int = 5
) -> list[dict]:

    if k <= 0:
        raise ValueError("k must be greater than 0")

    if top_k <= 0:
        raise ValueError("top_k must be greater than 0")

    fused_results = {}

    retrieval_lists = [
        ("dense", dense_results),
        ("sparse", sparse_results)
    ]

    for source, results in retrieval_lists:

        for rank, result in enumerate(results, start=1):

            chunk_id = result["chunk_id"]

            if chunk_id not in fused_results:
                fused_results[chunk_id] = {
                    "chunk_id": chunk_id,
                    "chunk": result["chunk"],
                    "page_number": result.get("page_number"),
                    "rrf_score": 0.0,
                    "dense_rank": None,
                    "sparse_rank": None
                }

            fused_results[chunk_id]["rrf_score"] += 1 / (k + rank)

            fused_results[chunk_id][f"{source}_rank"] = rank

    ranked_results = sorted(
        fused_results.values(),
        key=lambda item: item["rrf_score"],
        reverse=True
    )

    return ranked_results[:top_k]
