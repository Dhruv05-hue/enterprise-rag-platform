
from sentence_transformers import SentenceTransformer
import numpy as np

MODEL_NAME = "intfloat/multilingual-e5-small"

# Load the pretrained embedding model once.
embedding_model = SentenceTransformer(MODEL_NAME)


def generate_embedding(
    text: str,
    text_type: str = "passage"
) -> list[float]:

    if not text or not text.strip():
        raise ValueError("Text cannot be empty")

    if text_type not in ("passage", "query"):
        raise ValueError("text_type must be 'passage' or 'query'")

    # Apply the required E5 prefix.
    formatted_text = f"{text_type}: {text}"

    # Generate the embedding.
    embedding = embedding_model.encode(
        formatted_text,
        normalize_embeddings=True,
        convert_to_numpy=True
    )

    return embedding.tolist()

def calculate_similarity(
    embedding1: list[float],
    embedding2: list[float]
) -> float:

    if len(embedding1) != len(embedding2):
        raise ValueError("Embeddings must have the same dimensions")

    similarity = np.dot(embedding1, embedding2)

    return float(similarity)


def generate_embeddings(
    texts: list[str],
    text_type: str = "passage"
) -> list[list[float]]:

    if not texts:
        return []

    if text_type not in ("passage", "query"):
        raise ValueError("text_type must be 'passage' or 'query'")

    if any(not text or not text.strip() for text in texts):
        raise ValueError("Texts cannot contain empty values")

    formatted_texts = [
        f"{text_type}: {text}"
        for text in texts
    ]

    embeddings = embedding_model.encode(
        formatted_texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=True
    )

    return embeddings.tolist()

