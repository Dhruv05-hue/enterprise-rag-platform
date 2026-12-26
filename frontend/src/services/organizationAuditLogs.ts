
import api from "./api";

export interface OrganizationAuditLog {
  id: number;
  user_id: number | null;
  organization_id: number | null;
  document_id: number | null;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface OrganizationAuditLogFilters {
  skip?: number;
  limit?: number;
  action?: string;
  user_id?: number;
  document_id?: number;
  start_date?: string;
  end_date?: string;
}

export interface OrganizationAuditLogResponse {
  total: number;
  skip: number;
  limit: number;
  items: OrganizationAuditLog[];
}

export async function getOrganizationAuditLogs(
  organizationId: number,
  filters: OrganizationAuditLogFilters = {}
): Promise<OrganizationAuditLogResponse> {
  const params = Object.fromEntries(
    Object.entries(filters).filter(
      ([, value]) => value !== undefined && value !== ""
    )
  );

  const response = await api.get<OrganizationAuditLogResponse>(
    `/organizations/${organizationId}/audit-logs`,
    { params }
  );

  return response.data;
}
