
import api from "./api";

// Document returned by the backend.
export interface DocumentItem {
  id: number;
  filename: string;
  ownership_type: string;
  access_scope: string;
  status: string;
  file_size: number;
  created_at: string;
}

// Response returned by GET /documents/
export interface DocumentListResponse {
  total_documents: number;
  documents: DocumentItem[];
}

// Response returned by POST /documents/upload.
export interface DocumentUploadResponse {
  document_id: number;
  ingestion_job_id: number;
  rq_job_id: string;
  filename: string;
  status: string;
  queue_status: string;
}

// Fetch documents accessible to the authenticated user.
export async function getDocuments(): Promise<DocumentListResponse> {
  const response = await api.get<DocumentListResponse>("/documents/");

  return response.data;
}

// Upload a PDF document.
export async function uploadDocument(
  file: File,
  onProgress?: (percentage: number) => void
): Promise<DocumentUploadResponse> {
  const formData = new FormData();

  formData.append("file", file);

  const response = await api.post<DocumentUploadResponse>(
    "/documents/upload",
    formData,
    {
      onUploadProgress: (progressEvent) => {
        if (!progressEvent.total || !onProgress) {
          return;
        }

        const percentage = Math.round(
          (progressEvent.loaded * 100) / progressEvent.total
        );

        onProgress(Math.min(percentage, 100));
      },
    }
  );

  return response.data;
}

// Retrieve an authorized PDF as a Blob.
// Backend authorization is enforced by GET /documents/{id}/download.
export async function downloadDocument(
  documentId: number
): Promise<Blob> {
  if (!Number.isInteger(documentId) || documentId <= 0) {
    throw new Error("Invalid document ID.");
  }

  const response = await api.get<Blob>(
    `/documents/${documentId}/download`,
    {
      responseType: "blob",
    }
  );

  return response.data;
}
