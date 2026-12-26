
import api from "./api";

// A document belonging to an organization.
export interface OrganizationDocumentItem {
  id: number;
  filename: string;
  ownership_type: string;
  access_scope: string;
  status: string;
  file_size: number;
  uploaded_by_user_id: number;
  created_at: string;
}

// Response from GET /organizations/{id}/documents.
export interface OrganizationDocumentListResponse {
  organization_id: number;
  total_documents: number;
  documents: OrganizationDocumentItem[];
}

// Response from POST /organizations/{id}/documents/upload.
export interface OrganizationDocumentUploadResponse {
  message: string;
  organization_id: number;
  document_id: number;
  ingestion_job_id: number;
  rq_job_id: string;
  filename: string;
  status: string;
  queue_status: "dispatched" | "pending_dispatch";
}

// Fetch documents belonging to an organization.
export async function getOrganizationDocuments(
  organizationId: number
): Promise<OrganizationDocumentListResponse> {
  const response =
    await api.get<OrganizationDocumentListResponse>(
      `/organizations/${organizationId}/documents`
    );

  return response.data;
}

// Upload a PDF to an organization.
export async function uploadOrganizationDocument(
  organizationId: number,
  file: File,
  onProgress?: (percentage: number) => void
): Promise<OrganizationDocumentUploadResponse> {
  const formData = new FormData();

  formData.append("file", file);

  const response =
    await api.post<OrganizationDocumentUploadResponse>(
      `/organizations/${organizationId}/documents/upload`,
      formData,
      {
        onUploadProgress: (progressEvent) => {
          if (!progressEvent.total || !onProgress) {
            return;
          }

          const percentage = Math.round(
            (progressEvent.loaded / progressEvent.total) * 100
          );

          onProgress(Math.min(percentage, 100));
        },
      }
    );

  return response.data;
}
