
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database.models import Document, DocumentChunk, DocumentPage
from app.ingestion.embedding_service import generate_embeddings
from app.security.authorization_query import (
    get_authorized_document_condition,
)


def semantic_search(
    db: Session,
    question: str,
    document_id: int,
    user_id: int,
    top_k: int = 5,
):

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if user_id <= 0:
        raise ValueError("Invalid user ID.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than 0.")

    # Step 1: Generate query embedding.
    query_embedding = generate_embeddings(
        [question],
        text_type="query",
    )[0]

    # Step 2: Calculate vector distance.
    distance = DocumentChunk.embedding.cosine_distance(
        query_embedding
    )

    # Step 3: Build an authorization-aware SQL query.
    authorized_document = get_authorized_document_condition(
        user_id=user_id,
        required_permission="read",
    )

    statement = (
        select(
            DocumentChunk,
            DocumentPage.page_number,
            distance.label("distance"),
        )
        .join(
            DocumentPage,
            DocumentChunk.document_page_id == DocumentPage.id,
        )
        .join(
            Document,
            Document.id == DocumentPage.document_id,
        )
        .where(DocumentPage.document_id == document_id)
        .where(DocumentChunk.embedding.is_not(None))
        .where(Document.status == "processed")
        .where(authorized_document)
        .order_by(distance)
        .limit(top_k)
    )

    results = db.execute(statement).all()

    normalized_results = []

    for chunk, page_number, distance in results:
        normalized_results.append({
            "chunk_id": chunk.id,
            "chunk": chunk.text,
            "dense_score": float(distance),
            "page_number": page_number,
        })

    return normalized_results
