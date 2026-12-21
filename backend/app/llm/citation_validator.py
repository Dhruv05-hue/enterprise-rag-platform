
def validate_citations(
    citations: list[dict],
    retrieved_results: list[dict],
    document_id: int
) -> list[dict]:

    valid_citations = []

    # Build a lookup of the actual retrieved chunks.
    retrieved_sources = {
        result["chunk_id"]: result
        for result in retrieved_results
    }

    for citation in citations:

        chunk_id = citation.get("chunk_id")

        # Check whether the chunk was actually retrieved.
        if chunk_id not in retrieved_sources:
            continue

        retrieved_chunk = retrieved_sources[chunk_id]

        # Check document identity.
        if citation.get("document_id") != document_id:
            continue

        # Check page number.
        if citation.get("page_number") != retrieved_chunk.get("page_number"):
            continue

        valid_citations.append({
            "document_id": document_id,
            "chunk_id": chunk_id,
            "page_number": retrieved_chunk.get("page_number")
        })

    return valid_citations
