
import {
  useCallback,
  useEffect,
  useState,
  type ChangeEvent,
  type FormEvent,
} from "react";
import { useNavigate, useParams } from "react-router-dom";

import { useToast } from "../../context/ToastContext";

import {
  addOrganizationMember,
  getOrganizationMembers,
  getUserOrganizations,
  removeOrganizationMember,
  updateOrganizationMemberRole,
  type OrganizationListItem,
  type OrganizationMember,
} from "../../services/organizationService";

import {
  getOrganizationDocuments,
  uploadOrganizationDocument,
  type OrganizationDocumentItem,
} from "../../services/organizationDocuments";

function getErrorMessage(error: unknown): string {
  const apiError = error as {
    response?: {
      data?: {
        detail?: string;
      };
    };
    message?: string;
  };

  return (
    apiError.response?.data?.detail ||
    apiError.message ||
    "Something went wrong. Please try again."
  );
}

function getRoleStyles(role: string): string {
  switch (role) {
    case "owner":
      return "bg-purple-500/10 text-purple-300 border-purple-500/20";
    case "admin":
      return "bg-blue-500/10 text-blue-300 border-blue-500/20";
    default:
      return "bg-slate-500/10 text-slate-300 border-slate-500/20";
  }
}

function getDocumentStatusStyles(status: string): string {
  switch (status.toLowerCase()) {
    case "completed":
      return "bg-green-500/10 text-green-300 border-green-500/20";
    case "failed":
      return "bg-red-500/10 text-red-300 border-red-500/20";
    case "processing":
      return "bg-blue-500/10 text-blue-300 border-blue-500/20";
    case "queued":
      return "bg-yellow-500/10 text-yellow-300 border-yellow-500/20";
    default:
      return "bg-slate-500/10 text-slate-300 border-slate-500/20";
  }
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDate(date: string): string {
  return new Date(date).toLocaleString();
}

export default function OrganizationDetailsPage() {
  const { organizationId } = useParams<{ organizationId: string }>();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const parsedOrganizationId = Number(organizationId);

  const [organization, setOrganization] =
    useState<OrganizationListItem | null>(null);

  const [members, setMembers] = useState<OrganizationMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [membersLoading, setMembersLoading] = useState(false);
  const [pageError, setPageError] = useState("");

  const [email, setEmail] = useState("");
  const [addingMember, setAddingMember] = useState(false);

  const [updatingUserId, setUpdatingUserId] = useState<number | null>(null);
  const [removingUserId, setRemovingUserId] = useState<number | null>(null);

  // Organization document state.
  const [documents, setDocuments] = useState<OrganizationDocumentItem[]>([]);
  const [documentsLoading, setDocumentsLoading] = useState(false);
  const [documentsError, setDocumentsError] = useState("");

  const [uploadingDocument, setUploadingDocument] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

  const loadMembers = useCallback(async () => {
    if (!Number.isInteger(parsedOrganizationId) || parsedOrganizationId <= 0) {
      setPageError("Invalid organization ID.");
      setLoading(false);
      return;
    }

    try {
      setMembersLoading(true);
      setPageError("");

      const [organizations, organizationMembers] = await Promise.all([
        getUserOrganizations(),
        getOrganizationMembers(parsedOrganizationId),
      ]);

      const currentOrganization = organizations.find(
        (item) => item.id === parsedOrganizationId
      );

      if (!currentOrganization) {
        setOrganization(null);
        setPageError("Organization not found or you do not have access.");
        setMembers([]);
        return;
      }

      setOrganization(currentOrganization);
      setMembers(organizationMembers);
    } catch (error) {
      setPageError(getErrorMessage(error));
    } finally {
      setLoading(false);
      setMembersLoading(false);
    }
  }, [parsedOrganizationId]);

  const loadDocuments = useCallback(async () => {
    if (!Number.isInteger(parsedOrganizationId) || parsedOrganizationId <= 0) {
      return;
    }

    try {
      setDocumentsLoading(true);
      setDocumentsError("");

      const response = await getOrganizationDocuments(parsedOrganizationId);

      setDocuments(response.documents);
    } catch (error) {
      setDocumentsError(getErrorMessage(error));
    } finally {
      setDocumentsLoading(false);
    }
  }, [parsedOrganizationId]);

  useEffect(() => {
    void loadMembers();
  }, [loadMembers]);

  useEffect(() => {
    if (organization?.id === parsedOrganizationId) {
      void loadDocuments();
    }
  }, [organization, parsedOrganizationId, loadDocuments]);

  const handleAddMember = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const normalizedEmail = email.trim().toLowerCase();

    if (!normalizedEmail) {
      showToast("error", "Email required", "Enter the member's email address.");
      return;
    }

    try {
      setAddingMember(true);

      await addOrganizationMember(parsedOrganizationId, normalizedEmail);

      showToast(
        "success",
        "Member added",
        `${normalizedEmail} was added to the organization.`
      );

      setEmail("");
      await loadMembers();
    } catch (error) {
      showToast("error", "Could not add member", getErrorMessage(error));
    } finally {
      setAddingMember(false);
    }
  };

  const handleRoleChange = async (
    userId: number,
    role: "admin" | "member"
  ) => {
    try {
      setUpdatingUserId(userId);

      await updateOrganizationMemberRole(
        parsedOrganizationId,
        userId,
        role
      );

      showToast("success", "Role updated", "The member's role was updated.");

      await loadMembers();
    } catch (error) {
      showToast("error", "Role update failed", getErrorMessage(error));
    } finally {
      setUpdatingUserId(null);
    }
  };

  const handleRemoveMember = async (member: OrganizationMember) => {
    const confirmed = window.confirm(
      `Remove ${member.email} from this organization?`
    );

    if (!confirmed) return;

    try {
      setRemovingUserId(member.user_id);

      await removeOrganizationMember(
        parsedOrganizationId,
        member.user_id
      );

      showToast(
        "success",
        "Member removed",
        `${member.email} was removed from the organization.`
      );

      await loadMembers();
    } catch (error) {
      showToast("error", "Could not remove member", getErrorMessage(error));
    } finally {
      setRemovingUserId(null);
    }
  };

  const handleDocumentUpload = async (
    event: ChangeEvent<HTMLInputElement>
  ) => {
    const file = event.target.files?.[0];

    if (!file) return;

    // Reset the input so the same file can be selected again if needed.
    event.target.value = "";

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      showToast(
        "error",
        "Invalid file",
        "Only PDF files are supported."
      );
      return;
    }

    const maxFileSize = 10 * 1024 * 1024;

    if (file.size > maxFileSize) {
      showToast(
        "error",
        "File too large",
        "The maximum PDF size is 10 MB."
      );
      return;
    }

    try {
      setUploadingDocument(true);
      setUploadProgress(0);

      const response = await uploadOrganizationDocument(
        parsedOrganizationId,
        file,
        setUploadProgress
      );

      setUploadProgress(100);

      if (response.queue_status === "pending_dispatch") {
        showToast(
          "success",
          "Document uploaded",
          "The document is saved. Background processing is awaiting queue dispatch."
        );
      } else {
        showToast(
          "success",
          "Document uploaded",
          "The document was uploaded and added to the ingestion queue."
        );
      }

      await loadDocuments();
    } catch (error) {
      showToast(
        "error",
        "Document upload failed",
        getErrorMessage(error)
      );
    } finally {
      setUploadingDocument(false);
      setUploadProgress(0);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-[300px] items-center justify-center text-slate-400">
        Loading organization...
      </div>
    );
  }

  if (pageError && !organization) {
    return (
      <div className="mx-auto max-w-5xl p-6">
        <button
          onClick={() => navigate("/organizations")}
          className="mb-6 text-sm text-blue-400 hover:text-blue-300"
        >
          ← Back to organizations
        </button>

        <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-5 text-red-300">
          {pageError}
        </div>
      </div>
    );
  }

  if (!organization) return null;

  const canManageMembers =
    organization.role === "owner" || organization.role === "admin";

  return (
    <div className="mx-auto max-w-6xl space-y-8 p-6">
      <div>
        <button
          onClick={() => navigate("/organizations")}
          className="mb-5 text-sm text-blue-400 transition hover:text-blue-300"
        >
          ← Back to organizations
        </button>

        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-blue-400">
              Organization workspace
            </p>

            <h1 className="mt-2 text-3xl font-bold text-white">
              {organization.name}
            </h1>

            <p className="mt-2 text-sm text-slate-400">
              Manage your organization, documents, and members.
            </p>
          </div>

          <span
            className={`w-fit rounded-full border px-3 py-1 text-xs font-semibold uppercase ${getRoleStyles(
              organization.role
            )}`}
          >
            {organization.role}
          </span>
        </div>
      </div>

      <section className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <p className="text-sm text-slate-400">Total members</p>
          <p className="mt-3 text-3xl font-bold text-white">
            {members.length}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <p className="text-sm text-slate-400">Your organization role</p>
          <p className="mt-3 text-3xl font-bold capitalize text-white">
            {organization.role}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <p className="text-sm text-slate-400">Organization documents</p>
          <p className="mt-3 text-3xl font-bold text-white">
            {documents.length}
          </p>
        </div>
      </section>

      {/* ORGANIZATION DOCUMENTS */}

      <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/70">
        <div className="flex flex-col justify-between gap-3 border-b border-slate-800 p-6 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-lg font-semibold text-white">
              Organization documents
            </h2>

            <p className="mt-1 text-sm text-slate-400">
              Upload and manage documents shared with organization members.
            </p>
          </div>

          <button
            onClick={() => void loadDocuments()}
            disabled={documentsLoading || uploadingDocument}
            className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {documentsLoading ? "Refreshing..." : "Refresh documents"}
          </button>
        </div>

        <div className="border-b border-slate-800 p-6">
          <label
            htmlFor="organization-document-upload"
            className="mb-2 block text-sm font-medium text-white"
          >
            Upload a PDF document
          </label>

          <p className="mb-4 text-xs text-slate-400">
            PDF files only. Maximum file size: 10 MB.
          </p>

          <input
            id="organization-document-upload"
            type="file"
            accept=".pdf,application/pdf"
            disabled={uploadingDocument}
            onChange={handleDocumentUpload}
            className="block w-full cursor-pointer rounded-lg border border-slate-700 bg-slate-950 text-sm text-slate-300 file:mr-4 file:border-0 file:bg-slate-800 file:px-4 file:py-3 file:text-sm file:font-medium file:text-white hover:file:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
          />

          {uploadingDocument && (
            <div className="mt-5">
              <div className="mb-2 flex justify-between text-xs text-slate-400">
                <span>Uploading document...</span>
                <span>{uploadProgress}%</span>
              </div>

              <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full bg-blue-500 transition-all duration-200"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>

              <p className="mt-2 text-xs text-slate-500">
                Upload progress measures file transfer. PDF processing happens
                separately in the background.
              </p>
            </div>
          )}
        </div>

        {documentsError && (
          <div className="m-5 rounded-lg border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-300">
            {documentsError}
            <button
              onClick={() => void loadDocuments()}
              className="ml-2 underline hover:text-red-200"
            >
              Retry
            </button>
          </div>
        )}

        {documentsLoading && documents.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-400">
            Loading organization documents...
          </div>
        ) : documents.length === 0 && !documentsError ? (
          <div className="p-10 text-center">
            <p className="text-sm font-medium text-slate-300">
              No organization documents yet.
            </p>
            <p className="mt-2 text-xs text-slate-500">
              Upload a PDF to make it available to authorized organization
              members.
            </p>
          </div>
        ) : documents.length > 0 ? (
          <div className="divide-y divide-slate-800">
            {documents.map((document) => (
              <div
                key={document.id}
                className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-slate-700 bg-slate-800 text-lg">
                    📄
                  </div>

                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-white">
                      {document.filename}
                    </p>

                    <p className="mt-1 text-xs text-slate-500">
                      ID: {document.id} · {formatFileSize(document.file_size)}
                    </p>

                    <p className="mt-1 text-xs text-slate-500">
                      Uploaded: {formatDate(document.created_at)}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3">
                  <span
                    className={`rounded-full border px-3 py-1 text-xs font-semibold capitalize ${getDocumentStatusStyles(
                      document.status
                    )}`}
                  >
                    {document.status}
                  </span>

                  <span className="text-xs text-slate-500">
                    User ID: {document.uploaded_by_user_id}
                  </span>
                </div>
              </div>
            ))}
          </div>
        ) : null}

        <div className="border-t border-slate-800 px-6 py-4">
          <p className="text-xs text-slate-500">
            Documents displayed here are limited by your current organization
            membership and document permissions.
          </p>
        </div>
      </section>

      {/* ADD ORGANIZATION MEMBER */}

      {canManageMembers && (
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6">
          <h2 className="text-lg font-semibold text-white">
            Add organization member
          </h2>

          <p className="mt-1 text-sm text-slate-400">
            Add an existing Northstar user using their registered email.
          </p>

          <form
            onSubmit={handleAddMember}
            className="mt-5 flex flex-col gap-3 sm:flex-row"
          >
            <input
              type="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="Enter registered email address"
              className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-950 px-4 py-3 text-sm text-white outline-none transition placeholder:text-slate-500 focus:border-blue-500"
            />

            <button
              type="submit"
              disabled={addingMember}
              className="rounded-lg bg-blue-600 px-6 py-3 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {addingMember ? "Adding..." : "Add member"}
            </button>
          </form>
        </section>
      )}

      {/* ORGANIZATION MEMBERS */}

      <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/70">
        <div className="flex flex-col justify-between gap-3 border-b border-slate-800 p-6 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-lg font-semibold text-white">
              Organization members
            </h2>

            <p className="mt-1 text-sm text-slate-400">
              People who have access to this organization.
            </p>
          </div>

          <button
            onClick={() => void loadMembers()}
            disabled={membersLoading}
            className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 transition hover:bg-slate-800 disabled:opacity-50"
          >
            {membersLoading ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        {pageError && (
          <div className="m-5 rounded-lg border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-300">
            {pageError}
          </div>
        )}

        {membersLoading && members.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-400">
            Loading members...
          </div>
        ) : members.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-400">
            No members found.
          </div>
        ) : (
          <div className="divide-y divide-slate-800">
            {members.map((member) => {
              const isOwner = member.role === "owner";

              return (
                <div
                  key={member.user_id}
                  className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-slate-700 bg-slate-800 font-semibold text-blue-300">
                      {member.email.charAt(0).toUpperCase()}
                    </div>

                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-white">
                        {member.email}
                      </p>

                      <p className="mt-1 text-xs text-slate-500">
                        User ID: {member.user_id}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-3">
                    <span
                      className={`rounded-full border px-3 py-1 text-xs font-semibold uppercase ${getRoleStyles(
                        member.role
                      )}`}
                    >
                      {member.role}
                    </span>

                    {canManageMembers && !isOwner && (
                      <>
                        <select
                          value={member.role}
                          disabled={updatingUserId === member.user_id}
                          onChange={(event) =>
                            void handleRoleChange(
                              member.user_id,
                              event.target.value as "admin" | "member"
                            )
                          }
                          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 outline-none focus:border-blue-500 disabled:opacity-50"
                        >
                          <option value="member">Member</option>
                          <option value="admin">Admin</option>
                        </select>

                        <button
                          onClick={() => void handleRemoveMember(member)}
                          disabled={
                            removingUserId === member.user_id ||
                            updatingUserId === member.user_id
                          }
                          className="rounded-lg border border-red-500/30 px-3 py-2 text-xs font-medium text-red-300 transition hover:bg-red-500/10 disabled:opacity-50"
                        >
                          {removingUserId === member.user_id
                            ? "Removing..."
                            : "Remove"}
                        </button>
                      </>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
