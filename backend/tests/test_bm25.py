
from app.retrieval.bm25_service import bm25_search

chunks = [
    "Employees receive 25 days of annual leave.",
    "Form HR-204 is required for annual leave requests.",
    "Berlin office attendance policy.",
    "Employees must submit their leave requests to HR."
]

query = "What is the procedure for Form HR-204?"

results = bm25_search(
    query=query,
    chunks=chunks,
    top_k=3
)

for index, result in enumerate(results, start=1):

    print(f"\nRank {index}")
    print("Chunk:", result["chunk"])
    print("Score:", result["score"])
