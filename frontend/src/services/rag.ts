
import api from "./api";

export interface RAGQueryRequest {
  question: string;
  document_id: number;
}

export interface RAGCitation {
  document_id: number;
  chunk_id: number;
  page_number: number | null;
}

export interface RAGQueryResponse {
  answer: string;
  citations: RAGCitation[];
  insufficient_context: boolean;
}

export async function queryRAG(
  payload: RAGQueryRequest
): Promise<RAGQueryResponse> {
  const response = await api.post<RAGQueryResponse>(
    "/rag/query",
    payload
  );

  return response.data;
}
