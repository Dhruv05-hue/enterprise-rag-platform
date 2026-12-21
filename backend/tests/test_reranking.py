
from app.retrieval.reranking_service import rerank_results


question = "What is the programme completion and class obtained?"

results = [
    {
        "chunk_id": 37,
        "chunk": "Programme Completion and Class Obtained: First Class with Distinction.",
        "rrf_score": 0.0325
    },
    {
        "chunk_id": 36,
        "chunk": "The student successfully completed the Bachelor of Science in Information Technology programme.",
        "rrf_score": 0.0325
    },
    {
        "chunk_id": 40,
        "chunk": "The university campus is located in Ahmedabad, Gujarat.",
        "rrf_score": 0.0200
    }
]


reranked_results = rerank_results(
    question=question,
    results=results,
    top_k=3
)


for rank, result in enumerate(reranked_results, start=1):

    print(f"\nRank: {rank}")
    print(f"Chunk ID: {result['chunk_id']}")
    print(f"RRF Score: {result['rrf_score']}")
    print(f"Rerank Score: {result['rerank_score']}")
    print(f"Text: {result['chunk']}")
