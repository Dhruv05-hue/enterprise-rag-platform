import sys
sys.path.insert(0, "backend")

from app.ingestion.embedding_service import (
    generate_embedding,
    calculate_similarity
)


sentence1 = "Artificial intelligence is transforming healthcare."

sentence2 = "AI is changing the medical industry."

sentence3 = "The weather is beautiful today."


# Generate embeddings
embedding1 = generate_embedding(sentence1)
embedding2 = generate_embedding(sentence2)
embedding3 = generate_embedding(sentence3)


# Calculate similarities
similarity_1_2 = calculate_similarity(
    embedding1,
    embedding2
)

similarity_1_3 = calculate_similarity(
    embedding1,
    embedding3
)


print("Similarity between related sentences:", similarity_1_2)
print("Similarity between unrelated sentences:", similarity_1_3)