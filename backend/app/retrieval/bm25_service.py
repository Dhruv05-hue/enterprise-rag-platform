import re

from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import (
    Document,
    DocumentChunk,
    DocumentPage,
)

from app.security.authorization_query import (
    get_authorized_document_condition,
)


def get_document_chunks(
    db: Session,
    document_id: int,
    user_id: int,
) -> list[DocumentChunk]:

    authorized_document = get_authorized_document_condition(
        user_id=user_id,
        required_permission="read",
    )

    statement = (
        select(DocumentChunk)
        .join(
            DocumentPage,
            DocumentChunk.document_page_id == DocumentPage.id,
        )
        .join(
            Document,
            Document.id == DocumentPage.document_id,
        )
        .where(Document.id == document_id)
        .where(Document.status == "processed")
        .where(authorized_document)
        .order_by(
            DocumentPage.page_number,
            DocumentChunk.chunk_index,
        )
    )

    return db.scalars(statement).all()


def tokenize_text(text: str) -> list[str]:
    """Convert text into lowercase word tokens."""

    if not text or not text.strip():
        return []

    return re.findall(r"\b\w+\b", text.lower())


def create_bm25_index(chunks: list[str]) -> BM25Okapi:

    tokenized_chunks = [
        tokenize_text(chunk)
        for chunk in chunks
    ]

    return BM25Okapi(tokenized_chunks)


def bm25_search(
    query: str,
    chunks: list[str],
    top_k: int = 5,
) -> list[dict]:

    if not chunks:
        return []

    if top_k <= 0:
        raise ValueError("top_k must be greater than 0")

    bm25 = create_bm25_index(chunks)

    tokenized_query = tokenize_text(query)

    if not tokenized_query:
        return []

    scores = bm25.get_scores(tokenized_query)

    ranked_indices = sorted(
        range(len(scores)),
        key=lambda index: scores[index],
        reverse=True,
    )

    results = []

    for index in ranked_indices[:top_k]:
        results.append({
            "chunk": chunks[index],
            "score": float(scores[index]),
        })

    return results


def bm25_search_database(
    db: Session,
    query: str,
    document_id: int,
    user_id: int,
    top_k: int = 5,
) -> list[dict]:

    if not query or not query.strip():
        return []

    if top_k <= 0:
        raise ValueError("top_k must be greater than 0")

    # Step 1: Retrieve only authorized chunks.
    chunks = get_document_chunks(
        db=db,
        document_id=document_id,
        user_id=user_id,
    )

    if not chunks:
        return []

    # Step 2: Extract authorized chunk text.
    chunk_texts = [
        chunk.text
        for chunk in chunks
    ]

    # Step 3: Build BM25 index.
    bm25 = create_bm25_index(chunk_texts)

    # Step 4: Tokenize query.
    tokenized_query = tokenize_text(query)

    if not tokenized_query:
        return []

    # Step 5: Calculate relevance scores.
    scores = bm25.get_scores(tokenized_query)

    # Step 6: Rank chunks.
    ranked_indices = sorted(
        range(len(scores)),
        key=lambda index: scores[index],
        reverse=True,
    )

    # Step 7: Return results.
    results = []

    for index in ranked_indices[:top_k]:
        results.append({
            "chunk_id": chunks[index].id,
            "chunk": chunks[index].text,
            "sparse_score": float(scores[index]),
        })

    return results
