import api from "./api";

// ------------------------------------------------------------
// TYPES
// ------------------------------------------------------------

export interface Organization {
  id: number;
  name: string;
  slug: string;
  is_active: boolean;
}

export type OrganizationRole = "owner" | "admin" | "member";

export interface OrganizationMember {
  user_id: number;
  email: string;
  role: OrganizationRole;
}

export interface CreateOrganizationResponse {
  id: number;
  name: string;
  slug: string;
  is_active: boolean;
}

export interface AddOrganizationMemberResponse {
  message: string;
  user_id: number;
  organization_id: number;
  role: OrganizationRole;
}

export interface UpdateOrganizationMemberRoleResponse {
  message: string;
  user_id: number;
  role: OrganizationRole;
}

export interface RemoveOrganizationMemberResponse {
  message: string;
  user_id: number;
}

export interface OrganizationListItem extends Organization {
  role: OrganizationRole;
}

export interface OrganizationSettings {
  id: number;
  name: string;
  slug: string;
  is_active: boolean;
  created_at: string;
  role: OrganizationRole;
}

export interface DeactivateOrganizationResponse {
  message: string;
}

// ------------------------------------------------------------
// CREATE ORGANIZATION
// ------------------------------------------------------------

export async function createOrganization(
  name: string
): Promise<CreateOrganizationResponse> {
  const response = await api.post<CreateOrganizationResponse>(
    "/organizations/",
    { name }
  );

  return response.data;
}

// ------------------------------------------------------------
// LIST USER ORGANIZATIONS
// ------------------------------------------------------------

export async function getUserOrganizations(): Promise<
  OrganizationListItem[]
> {
  const response = await api.get<OrganizationListItem[]>(
    "/organizations/"
  );

  return response.data;
}

// ------------------------------------------------------------
// ORGANIZATION SETTINGS
// ------------------------------------------------------------

export async function getOrganizationSettings(
  organizationId: number
): Promise<OrganizationSettings> {
  const response = await api.get<OrganizationSettings>(
    `/organizations/${organizationId}/settings`
  );

  return response.data;
}

export async function updateOrganizationName(
  organizationId: number,
  name: string
): Promise<OrganizationSettings> {
  const response = await api.patch<OrganizationSettings>(
    `/organizations/${organizationId}/settings`,
    { name }
  );

  return response.data;
}

export async function deactivateOrganization(
  organizationId: number
): Promise<DeactivateOrganizationResponse> {
  const response = await api.delete<DeactivateOrganizationResponse>(
    `/organizations/${organizationId}`
  );

  return response.data;
}

// ------------------------------------------------------------
// ADD ORGANIZATION MEMBER
// ------------------------------------------------------------

export async function addOrganizationMember(
  organizationId: number,
  email: string
): Promise<AddOrganizationMemberResponse> {
  const response = await api.post<AddOrganizationMemberResponse>(
    `/organizations/${organizationId}/members`,
    { email }
  );

  return response.data;
}

// ------------------------------------------------------------
// LIST ORGANIZATION MEMBERS
// ------------------------------------------------------------

export async function getOrganizationMembers(
  organizationId: number
): Promise<OrganizationMember[]> {
  const response = await api.get<OrganizationMember[]>(
    `/organizations/${organizationId}/members`
  );

  return response.data;
}

// ------------------------------------------------------------
// UPDATE MEMBER ROLE
// ------------------------------------------------------------

export async function updateOrganizationMemberRole(
  organizationId: number,
  userId: number,
  role: "admin" | "member"
): Promise<UpdateOrganizationMemberRoleResponse> {
  const response = await api.patch<UpdateOrganizationMemberRoleResponse>(
    `/organizations/${organizationId}/members/${userId}`,
    { role }
  );

  return response.data;
}

// ------------------------------------------------------------
// REMOVE ORGANIZATION MEMBER
// ------------------------------------------------------------

export async function removeOrganizationMember(
  organizationId: number,
  userId: number
): Promise<RemoveOrganizationMemberResponse> {
  const response = await api.delete<RemoveOrganizationMemberResponse>(
    `/organizations/${organizationId}/members/${userId}`
  );

  return response.data;

}