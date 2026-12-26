
import { useCallback, useEffect, useMemo, useState } from "react";
import { useOutletContext, useParams } from "react-router-dom";

import { useToast } from "../../context/ToastContext";

import DocumentAccessModal from "../../components/documents/DocumentAccessModal";

import {
  getDocumentPermissions,
  type DocumentPermissionRecord,
} from "../../services/documentPermissions";

import {
  getOrganizationDocuments,
  type OrganizationDocumentItem,
} from "../../services/organizationDocuments";

import type { DocumentItem } from "../../services/documents";
import type { OrganizationListItem } from "../../services/organizationService";

interface OrganizationOutletContext {
  organization: OrganizationListItem;
}

function getErrorMessage(error: unknown): string {
  const apiError = error as {
    response?: { data?: { detail?: string } };
    message?: string;
  };

  return (
    apiError.response?.data?.detail ||
    apiError.message ||
    "Something went wrong. Please try again."
  );
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function getStatusStyles(status: string): string {
  switch (status.toLowerCase()) {
    case "completed":
      return "border-emerald-500/20 bg-emerald-500/10 text-emerald-300";
    case "failed":
      return "border-red-500/20 bg-red-500/10 text-red-300";
    case "processing":
      return "border-blue-500/20 bg-blue-500/10 text-blue-300";
    case "queued":
      return "border-yellow-500/20 bg-yellow-500/10 text-yellow-300";
    default:
      return "border-slate-700 bg-slate-800 text-slate-300";
  }
}

function toDocumentItem(
  document: OrganizationDocumentItem
): DocumentItem {
  return {
    id: document.id,
    filename: document.filename,
    ownership_type: document.ownership_type,
    access_scope: document.access_scope,
    status: document.status,
    file_size: document.file_size,
    created_at: document.created_at,
  };
}

export default function OrganizationPermissionsPage() {
  const { organization } =
    useOutletContext<OrganizationOutletContext>();

  const { organizationId } = useParams<{ organizationId: string }>();
  const id = Number(organizationId);

  const { showToast } = useToast();

  const [documents, setDocuments] = useState<OrganizationDocumentItem[]>([]);
  const [permissionCounts, setPermissionCounts] = useState<
    Record<number, number | null>
  >({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  const [selectedDocument, setSelectedDocument] =
    useState<DocumentItem | null>(null);

  const [refreshing, setRefreshing] = useState(false);

  const loadDocuments = useCallback(async () => {
    try {
      setError("");

      const response = await getOrganizationDocuments(id);
      setDocuments(response.documents);

      // Retrieve permission counts independently.
      // A null count means the current user cannot manage that document.
      const countResults = await Promise.all(
        response.documents.map(async (document) => {
          try {
            const permissions: {
              permissions: DocumentPermissionRecord[];
            } = await getDocumentPermissions(document.id);

            const activeCount = permissions.permissions.filter(
              (permission) => permission.is_active
            ).length;

            return [document.id, activeCount] as const;
          } catch {
            return [document.id, null] as const;
          }
        })
      );

      setPermissionCounts(Object.fromEntries(countResults));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    }
  }, [id]);

  const refreshDocuments = async () => {
    try {
      setRefreshing(true);
      await loadDocuments();
    } finally {
      setRefreshing(false);
    }
  };

  useEffect(() => {
    const initialize = async () => {
      setLoading(true);
      await loadDocuments();
      setLoading(false);
    };

    void initialize();
  }, [loadDocuments]);

  const filteredDocuments = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();

    if (!query) return documents;

    return documents.filter((document) =>
      document.filename.toLowerCase().includes(query)
    );
  }, [documents, searchQuery]);

  const manageableDocuments = Object.values(permissionCounts).filter(
    (count) => count !== null
  );

  const totalActivePermissions = manageableDocuments.reduce(
    (total, count) => total + (count ?? 0),
    0
  );

  const documentsWithPermissions = manageableDocuments.filter(
    (count) => (count ?? 0) > 0
  ).length;

  const handleModalClose = () => {
    setSelectedDocument(null);
    void loadDocuments();
  };

  return (
    <div className="space-y-7">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold text-white">
            Document permissions
          </h2>

          <p className="mt-2 text-sm text-slate-400">
            Control who can access documents in {organization.name}.
          </p>
        </div>

        <button
          onClick={() => void refreshDocuments()}
          disabled={loading || refreshing}
          className="rounded-lg border border-slate-700 px-4 py-2.5 text-sm text-slate-300 transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {refreshing ? "Refreshing..." : "Refresh"}
        </button>
      </header>

      {/* Permission overview */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
          <p className="text-sm text-slate-400">Total documents</p>
          <p className="mt-2 text-3xl font-semibold text-white">
            {documents.length}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
          <p className="text-sm text-slate-400">
            Documents with permissions
          </p>
          <p className="mt-2 text-3xl font-semibold text-white">
            {documentsWithPermissions}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
          <p className="text-sm text-slate-400">
            Active permission grants
          </p>
          <p className="mt-2 text-3xl font-semibold text-white">
            {totalActivePermissions}
          </p>
        </div>
      </section>

      {/* Document directory */}
      <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/40">
        <div className="flex flex-col gap-4 border-b border-slate-800 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="font-semibold text-white">
              Document access directory
            </h3>
            <p className="mt-1 text-sm text-slate-400">
              Select a document to manage its permissions.
            </p>
          </div>

          <input
            type="text"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Search documents..."
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-white outline-none placeholder:text-slate-500 focus:border-blue-500 sm:max-w-xs"
          />
        </div>

        {loading ? (
          <div className="p-10 text-center text-sm text-slate-400">
            Loading organization documents...
          </div>
        ) : error ? (
          <div className="p-8 text-center">
            <p className="text-sm text-red-300">{error}</p>

            <button
              onClick={() => void refreshDocuments()}
              className="mt-4 rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800"
            >
              Try again
            </button>
          </div>
        ) : filteredDocuments.length === 0 ? (
          <div className="p-10 text-center">
            <p className="font-medium text-slate-300">
              {documents.length === 0
                ? "No organization documents found."
                : "No matching documents found."}
            </p>

            <p className="mt-2 text-sm text-slate-500">
              {documents.length === 0
                ? "Upload an organization document before managing its permissions."
                : "Try searching with a different filename."}
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-800">
            {filteredDocuments.map((document) => {
              const permissionCount = permissionCounts[document.id];

              return (
                <div
                  key={document.id}
                  className="flex flex-col gap-4 p-5 transition hover:bg-slate-800/30 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex min-w-0 items-start gap-3">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-red-500/20 bg-red-500/10 text-xs font-bold text-red-300">
                      PDF
                    </div>

                    <div className="min-w-0">
                      <p className="truncate font-medium text-white">
                        {document.filename}
                      </p>

                      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                        <span>ID: {document.id}</span>
                        <span>•</span>
                        <span>{formatFileSize(document.file_size)}</span>
                        <span>•</span>
                        <span>
                          {new Date(
                            document.created_at
                          ).toLocaleDateString()}
                        </span>
                      </div>

                      <div className="mt-2 flex flex-wrap items-center gap-2">
                        <span
                          className={`rounded-full border px-2.5 py-1 text-xs ${getStatusStyles(document.status)}`}
                        >
                          {document.status}
                        </span>

                        <span className="text-xs text-slate-400">
                          {permissionCount === null ||
                          permissionCount === undefined
                            ? "Permission details restricted"
                            : `${permissionCount} active grant${permissionCount === 1 ? "" : "s"}`}
                        </span>
                      </div>
                    </div>
                  </div>

                  <button
                    onClick={() =>
                      setSelectedDocument(toDocumentItem(document))
                    }
                    className="shrink-0 rounded-lg border border-blue-500/30 bg-blue-500/10 px-4 py-2.5 text-sm font-medium text-blue-300 transition hover:bg-blue-500/20"
                  >
                    Manage access
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {selectedDocument && (
        <DocumentAccessModal
          document={selectedDocument}
          onClose={handleModalClose}
        />
      )}
    </div>
  );
}
