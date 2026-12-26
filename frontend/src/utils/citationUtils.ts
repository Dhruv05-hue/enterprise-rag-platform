
import type { RAGCitation } from "../services/rag";

export function validateAndDeduplicateCitations(
  citations: RAGCitation[],
  selectedDocumentId: number
): RAGCitation[] {
  if (
    !Number.isInteger(selectedDocumentId) ||
    selectedDocumentId <= 0
  ) {
    return [];
  }

  const uniqueCitations = new Map<string, RAGCitation>();

  for (const citation of citations) {
    if (
      citation.document_id !== selectedDocumentId ||
      !Number.isInteger(citation.chunk_id) ||
      citation.chunk_id <= 0
    ) {
      continue;
    }

    if (
      citation.page_number !== null &&
      (!Number.isInteger(citation.page_number) ||
        citation.page_number <= 0)
    ) {
      continue;
    }

    const key = `${citation.document_id}:${citation.chunk_id}:${citation.page_number}`;

    if (!uniqueCitations.has(key)) {
      uniqueCitations.set(key, citation);
    }
  }

  return Array.from(uniqueCitations.values());
}
