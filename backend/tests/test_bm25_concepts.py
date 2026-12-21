
from app.retrieval.bm25_service import (
    create_bm25_index,
    tokenize_text
)

chunks = [
    "Employees receive 25 days of annual leave.",
    "Form HR-204 is required for annual leave requests.",
    "The programme completion certificate confirms the degree.",
    "Class obtained is First Class with Distinction.",
    "Students must complete their academic programme.",
    "The university issues provisional passing certificates.",
    "Employees must submit leave requests to HR.",
    "Annual leave policies apply to all employees.",
    "The completion date is mentioned on the certificate.",
    "The attendance policy applies to university students."
]

query = "programme completion and class obtained"

# Build BM25 index
bm25 = create_bm25_index(chunks)

# Tokenize query
query_tokens = tokenize_text(query)

# Calculate scores
scores = bm25.get_scores(query_tokens)

# Rank results
ranked_indices = sorted(
    range(len(scores)),
    key=lambda index: scores[index],
    reverse=True
)

for rank, index in enumerate(ranked_indices, start=1):

    print(f"\nRank: {rank}")
    print("Chunk:", chunks[index])
    print("Score:", float(scores[index]))

print("\n--- IDF VALUES ---")

for token in query_tokens:
    print(f"{token}: {bm25.idf.get(token)}")
