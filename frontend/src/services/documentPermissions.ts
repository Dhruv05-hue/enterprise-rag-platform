
import api from "./api";

export type DocumentPermissionLevel = "read" | "write" | "manage";

export interface PermissionCandidate {
  id: number;
  email: string;
}

export interface DocumentPermissionRecord {
  id: number;
  user_id: number;
  email: string;
  permission: DocumentPermissionLevel;
  granted_by_user_id: number | null;
  revoked_at: string | null;
  created_at: string;
  is_active: boolean;
}

export interface DocumentPermissionsResponse {
  document_id: number;
  total_permissions: number;
  permissions: DocumentPermissionRecord[];
}

export interface GrantDocumentPermissionResponse {
  message: string;
  permission_id: number;
  document_id: number;
  user_id: number;
  permission: DocumentPermissionLevel;
  granted_by_user_id: number | null;
  created_at: string;
}

export interface UpdateDocumentPermissionResponse {
  message: string;
  document_id: number;
  user_id: number;
  permission_id: number;
  permission: DocumentPermissionLevel;
}

export interface RevokeDocumentPermissionResponse {
  message: string;
  document_id: number;
  user_id: number;
  revoked_at: string;
}

export async function findPermissionCandidate(
  documentId: number,
  email: string
): Promise<PermissionCandidate> {
  const response = await api.get<PermissionCandidate>(
    `/documents/${documentId}/permission-candidates`,
    {
      params: { email },
    }
  );

  return response.data;
}

export async function grantDocumentPermission(
  documentId: number,
  userId: number,
  permission: DocumentPermissionLevel
): Promise<GrantDocumentPermissionResponse> {
  const response = await api.post<GrantDocumentPermissionResponse>(
    `/documents/${documentId}/permissions`,
    {
      user_id: userId,
      permission,
    }
  );

  return response.data;
}

export async function getDocumentPermissions(
  documentId: number
): Promise<DocumentPermissionsResponse> {
  const response = await api.get<DocumentPermissionsResponse>(
    `/documents/${documentId}/permissions`
  );

  return response.data;
}

export async function updateDocumentPermission(
  documentId: number,
  userId: number,
  permission: DocumentPermissionLevel
): Promise<UpdateDocumentPermissionResponse> {
  const response = await api.patch<UpdateDocumentPermissionResponse>(
    `/documents/${documentId}/permissions/${userId}`,
    {
      permission,
    }
  );

  return response.data;
}

export async function revokeDocumentPermission(
  documentId: number,
  userId: number
): Promise<RevokeDocumentPermissionResponse> {
  const response = await api.delete<RevokeDocumentPermissionResponse>(
    `/documents/${documentId}/permissions/${userId}`
  );

  return response.data;
}
