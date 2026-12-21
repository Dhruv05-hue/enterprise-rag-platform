
def build_context(results: list[dict], document_id: int) -> str:

    if not results:
        return "No relevant context was found."

    context_parts = []

    for result in results:

        chunk_id = result["chunk_id"]
        chunk_text = result["chunk"].strip()
        page_number = result.get("page_number")

        if not chunk_text:
            continue

        source = (
            f"SOURCE {len(context_parts) + 1}\n"
            f"Document ID: {document_id}\n"
            f"Chunk ID: {chunk_id}\n"
            f"Page Number: {page_number if page_number is not None else 'Unknown'}\n\n"
            f"Content:\n"
            f"{chunk_text}"
        )

        context_parts.append(source)

    if not context_parts:
        return "No relevant context was found."

    return "\n\n".join(context_parts)
