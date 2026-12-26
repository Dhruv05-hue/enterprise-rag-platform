
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ChangeEvent,
} from "react";

import { useOutletContext, useParams } from "react-router-dom";

import { useToast } from "../../context/ToastContext";

import {
  getOrganizationDocuments,
  uploadOrganizationDocument,
  type OrganizationDocumentItem,
} from "../../services/organizationDocuments";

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

function getDocumentStatusStyles(status: string): string {
  switch (status.toLowerCase()) {
    case "completed":
      return "border-green-500/20 bg-green-500/10 text-green-300";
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

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDate(date: string): string {
  return new Date(date).toLocaleString();
}

export default function OrganizationDocumentsPage() {
  const { organization } =
    useOutletContext<OrganizationOutletContext>();

  const { organizationId } = useParams<{ organizationId: string }>();
  const id = Number(organizationId);

  const { showToast } = useToast();

  const [documents, setDocuments] = useState<OrganizationDocumentItem[]>([]);
  const [documentsLoading, setDocumentsLoading] = useState(true);
  const [documentsError, setDocumentsError] = useState("");

  const [uploadingDocument, setUploadingDocument] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

  const [searchQuery, setSearchQuery] = useState("");

  const loadDocuments = useCallback(async () => {
    try {
      setDocumentsLoading(true);
      setDocumentsError("");

      const response = await getOrganizationDocuments(id);
      setDocuments(response.documents);
    } catch (error) {
      setDocumentsError(getErrorMessage(error));
    } finally {
      setDocumentsLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  const filteredDocuments = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();

    if (!query) return documents;

    return documents.filter((document) =>
      document.filename.toLowerCase().includes(query)
    );
  }, [documents, searchQuery]);

  const handleDocumentUpload = async (
    event: ChangeEvent<HTMLInputElement>
  ) => {
    const file = event.target.files?.[0];

    if (!file) return;

    event.target.value = "";

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      showToast("error", "Invalid file", "Only PDF files are supported.");
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      showToast("error", "File too large", "The maximum PDF size is 10 MB.");
      return;
    }

    try {
      setUploadingDocument(true);
      setUploadProgress(0);

      const response = await uploadOrganizationDocument(
        id,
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

  return (
    <div className="min-w-0 space-y-6">

      {/* Page heading */}
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-white">
            Documents
          </h2>

          <p className="mt-1.5 text-sm text-slate-400">
            Manage the shared knowledge base of {organization.name}.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadDocuments()}
          disabled={documentsLoading || uploadingDocument}
          className="inline-flex w-fit items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm font-medium text-slate-300 transition hover:border-slate-600 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span aria-hidden="true">↻</span>
          {documentsLoading ? "Refreshing..." : "Refresh"}
        </button>
      </header>

      {/* Compact upload panel */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 sm:p-5">
        <div className="mb-4 flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
          <div>
            <h3 className="text-base font-semibold text-white">
              Upload documents
            </h3>

            <p className="mt-1 text-xs text-slate-400">
              Add PDF files to your organization's shared knowledge base.
            </p>
          </div>

          <span className="w-fit rounded-full border border-slate-700 bg-slate-800 px-3 py-1 text-xs text-slate-400">
            PDF · Maximum 10 MB
          </span>
        </div>

        <label
          htmlFor="organization-document-upload"
          className={`group flex min-h-[104px] cursor-pointer items-center justify-center gap-4 rounded-lg border border-dashed border-slate-700 bg-slate-950/50 px-4 py-5 transition hover:border-blue-500/60 hover:bg-blue-500/5 sm:min-h-[116px] ${
            uploadingDocument ? "pointer-events-none opacity-50" : ""
          }`}
        >
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-blue-500/20 bg-blue-500/10 text-xl text-blue-300 transition group-hover:bg-blue-500/20">
            ↑
          </div>

          <div className="min-w-0">
            <p className="text-sm font-semibold text-white">
              {uploadingDocument
                ? "Uploading document..."
                : "Choose a PDF file to upload"}
            </p>

            <p className="mt-1 text-xs text-slate-500">
              Click to browse your files
            </p>
          </div>

          <input
            id="organization-document-upload"
            type="file"
            accept=".pdf,application/pdf"
            disabled={uploadingDocument}
            onChange={handleDocumentUpload}
            className="hidden"
          />
        </label>

        {/* Upload progress */}
        {uploadingDocument && (
          <div className="mt-4">
            <div className="mb-2 flex justify-between text-xs text-slate-400">
              <span>Uploading document...</span>
              <span>{uploadProgress}%</span>
            </div>

            <div
              className="h-2 overflow-hidden rounded-full bg-slate-800"
              role="progressbar"
              aria-valuenow={uploadProgress}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="Document upload progress"
            >
              <div
                className="h-full rounded-full bg-blue-500 transition-all duration-200"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>

            <p className="mt-2 text-xs text-slate-500">
              File transfer and background PDF processing are separate
              operations.
            </p>
          </div>
        )}
      </section>

      {/* Uploaded documents */}
      <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/60">

        {/* Document section heading and search */}
        <div className="flex flex-col justify-between gap-4 border-b border-slate-800 p-4 sm:flex-row sm:items-center sm:p-5">
          <div>
            <h3 className="text-base font-semibold text-white">
              Uploaded documents
            </h3>

            <p className="mt-1 text-xs text-slate-500">
              {searchQuery.trim()
                ? `${filteredDocuments.length} of ${documents.length} documents`
                : `${documents.length} documents`}
            </p>
          </div>

          <div className="relative w-full sm:max-w-xs">
            <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500">
              ⌕
            </span>

            <input
              type="search"
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="Search documents..."
              aria-label="Search organization documents"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2.5 pl-9 pr-10 text-sm text-white outline-none transition placeholder:text-slate-500 focus:border-blue-500"
            />

            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                aria-label="Clear document search"
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 transition hover:text-white"
              >
                ×
              </button>
            )}
          </div>
        </div>

        {/* Loading error */}
        {documentsError && (
          <div className="m-4 rounded-lg border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-300">
            <p>{documentsError}</p>

            <button
              type="button"
              onClick={() => void loadDocuments()}
              className="mt-2 font-medium underline hover:text-red-200"
            >
              Try again
            </button>
          </div>
        )}

        {/* Initial loading */}
        {documentsLoading && documents.length === 0 ? (
          <div className="flex min-h-48 flex-col items-center justify-center gap-3 p-8 text-center">
            <div className="h-7 w-7 animate-spin rounded-full border-2 border-slate-700 border-t-blue-500" />
            <p className="text-sm text-slate-400">
              Loading organization documents...
            </p>
          </div>
        ) : documents.length === 0 && !documentsError ? (
          /* No documents */
          <div className="flex min-h-48 flex-col items-center justify-center p-8 text-center">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl border border-slate-700 bg-slate-800 text-blue-300">
              <span className="text-xl">PDF</span>
            </div>

            <p className="text-sm font-semibold text-slate-300">
              No organization documents yet
            </p>

            <p className="mt-2 max-w-sm text-xs leading-relaxed text-slate-500">
              Upload your first PDF to make it available to authorized
              organization members.
            </p>
          </div>
        ) : filteredDocuments.length === 0 && !documentsError ? (
          /* No search results */
          <div className="flex min-h-40 flex-col items-center justify-center p-8 text-center">
            <p className="text-sm font-medium text-slate-300">
              No matching documents found.
            </p>

            <p className="mt-2 text-xs text-slate-500">
              Try searching with a different filename.
            </p>

            <button
              type="button"
              onClick={() => setSearchQuery("")}
              className="mt-3 text-xs font-medium text-blue-400 hover:text-blue-300"
            >
              Clear search
            </button>
          </div>
        ) : (
          /* Document list */
          <div className="divide-y divide-slate-800">
            {filteredDocuments.map((document) => (
              <article
                key={document.id}
                className="flex flex-col justify-between gap-4 px-4 py-4 transition hover:bg-slate-800/30 sm:flex-row sm:items-center sm:px-5"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-blue-500/20 bg-blue-500/10 text-xs font-bold text-blue-300">
                    PDF
                  </div>

                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-white">
                      {document.filename}
                    </p>

                    <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
                      <span>ID: {document.id}</span>
                      <span aria-hidden="true">·</span>
                      <span>{formatFileSize(document.file_size)}</span>
                    </div>

                    <p className="mt-1 text-xs text-slate-500">
                      Uploaded {formatDate(document.created_at)}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3 sm:justify-end">
                  <span
                    className={`rounded-full border px-3 py-1 text-xs font-semibold capitalize ${getDocumentStatusStyles(
                      document.status
                    )}`}
                  >
                    {document.status}
                  </span>

                  <span className="text-xs text-slate-500">
                    User #{document.uploaded_by_user_id}
                  </span>
                </div>
              </article>
            ))}
          </div>
        )}

        {/* Footer */}
        <div className="border-t border-slate-800 px-4 py-3 sm:px-5">
          <p className="text-xs text-slate-500">
            Documents displayed here are limited by your current organization
            membership and document permissions.
          </p>
        </div>
      </section>
    </div>
  );
}
