
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  getDocuments,
  type DocumentItem,
} from "../../services/documents";
import UploadDocumentModal from "../../components/documents/UploadDocumentModal";
import DocumentAccessModal from "../../components/documents/DocumentAccessModal";

type StatusFilter =
  | "all"
  | "queued"
  | "processing"
  | "processed"
  | "failed";

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDate(date: string): string {
  return new Date(date).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function normalizeStatus(status: string): string {
  const normalized = status.toLowerCase();

  if (normalized === "completed") return "processed";

  return normalized;
}

function getStatusStyle(status: string): string {
  switch (normalizeStatus(status)) {
    case "processed":
      return "border-emerald-400/20 bg-emerald-400/10 text-emerald-300";

    case "processing":
      return "border-blue-400/20 bg-blue-400/10 text-blue-300";

    case "queued":
      return "border-amber-400/20 bg-amber-400/10 text-amber-300";

    case "failed":
      return "border-rose-400/20 bg-rose-400/10 text-rose-300";

    default:
      return "border-slate-400/20 bg-slate-400/10 text-slate-300";
  }
}

function StatusBadge({ status }: { status: string }) {
  const normalizedStatus = normalizeStatus(status);

  const statusLabels: Record<string, string> = {
    queued: "Queued",
    processing: "Processing",
    processed: "Processed",
    failed: "Failed",
  };

  const label =
    statusLabels[normalizedStatus] ??
    status.charAt(0).toUpperCase() + status.slice(1);

  return (
    <span
      className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-medium ${getStatusStyle(normalizedStatus)}`}
    >
      {label}
    </span>
  );
}

const statusFilters: { label: string; value: StatusFilter }[] = [
  { label: "All documents", value: "all" },
  { label: "Queued", value: "queued" },
  { label: "Processing", value: "processing" },
  { label: "Processed", value: "processed" },
  { label: "Failed", value: "failed" },
];

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [totalDocuments, setTotalDocuments] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");

  // Upload modal state
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);

  // Document access modal state
  const [selectedDocument, setSelectedDocument] =
    useState<DocumentItem | null>(null);

  const loadDocuments = useCallback(async () => {
    setIsLoading(true);
    setError("");

    try {
      const response = await getDocuments();

      setDocuments(response.documents);
      setTotalDocuments(response.total_documents);
    } catch {
      setError("Unable to load your documents. Please try again.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  // Apply filename search and status filtering.
  const filteredDocuments = useMemo(() => {
    const normalizedQuery = searchQuery.trim().toLowerCase();

    return documents.filter((document) => {
      const matchesSearch = document.filename
        .toLowerCase()
        .includes(normalizedQuery);

      const matchesStatus =
        statusFilter === "all" ||
        normalizeStatus(document.status) === statusFilter;

      return matchesSearch && matchesStatus;
    });
  }, [documents, searchQuery, statusFilter]);

  const processedCount = documents.filter(
    (document) => normalizeStatus(document.status) === "processed"
  ).length;

  const processingCount = documents.filter(
    (document) => normalizeStatus(document.status) === "processing"
  ).length;

  const queuedCount = documents.filter(
    (document) => normalizeStatus(document.status) === "queued"
  ).length;

  const failedCount = documents.filter(
    (document) => normalizeStatus(document.status) === "failed"
  ).length;

  const statistics = [
    {
      label: "Total documents",
      value: totalDocuments,
      icon: "▤",
      color: "text-blue-300",
      iconBackground: "bg-blue-400/10",
    },
    {
      label: "Processed",
      value: processedCount,
      icon: "✓",
      color: "text-emerald-300",
      iconBackground: "bg-emerald-400/10",
    },
    {
      label: "In progress",
      value: processingCount + queuedCount,
      icon: "◷",
      color: "text-amber-300",
      iconBackground: "bg-amber-400/10",
    },
    {
      label: "Failed",
      value: failedCount,
      icon: "!",
      color: "text-rose-300",
      iconBackground: "bg-rose-400/10",
    },
  ];

  return (
    <div className="mx-auto w-full max-w-[1400px] space-y-8 pb-8">
      {/* Page heading */}
      <section className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
        <div>
          <div className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-blue-400" />

            <span className="text-xs font-semibold uppercase tracking-[0.22em] text-blue-300">
              Knowledge management
            </span>
          </div>

          <h1 className="mt-3 text-3xl font-bold tracking-tight text-white sm:text-4xl">
            Document library
          </h1>

          <p className="mt-3 max-w-xl text-sm leading-6 text-slate-400">
            Organize, manage and monitor your documents. Your knowledge base,
            all in one place.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="rounded-xl border border-white/[0.08] bg-white/[0.03] px-4 py-3">
            <p className="text-xs text-slate-500">Your workspace</p>

            <p className="mt-1 text-sm font-semibold text-white">
              {totalDocuments} documents
            </p>
          </div>

          {/* Upload PDF button */}
          <button
            type="button"
            onClick={() => setIsUploadModalOpen(true)}
            className="group inline-flex items-center justify-center gap-2.5 rounded-xl border border-blue-400/30 bg-gradient-to-r from-blue-600 to-blue-500 px-6 py-3.5 text-sm font-semibold text-white shadow-lg shadow-blue-950/40 transition-all duration-200 hover:-translate-y-0.5 hover:from-blue-500 hover:to-cyan-500 hover:shadow-lg hover:shadow-blue-500/20 active:translate-y-0"
          >
            <svg
              viewBox="0 0 24 24"
              fill="none"
              className="h-4 w-4 transition-transform duration-200 group-hover:-translate-y-0.5"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M12 16V4m0 0L7 9m5-5 5 5" />
              <path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" />
            </svg>
            Upload PDF
          </button>
        </div>
      </section>

      {/* Statistics */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {statistics.map((stat) => (
          <div
            key={stat.label}
            className="rounded-2xl border border-white/[0.07] bg-[#101A30]/80 p-5 shadow-lg shadow-black/10 transition hover:border-white/[0.12]"
          >
            <div className="flex items-center justify-between">
              <p className="text-sm text-slate-400">{stat.label}</p>

              <span
                className={`flex h-9 w-9 items-center justify-center rounded-xl text-lg ${stat.color} ${stat.iconBackground}`}
              >
                {stat.icon}
              </span>
            </div>

            <p className="mt-4 text-3xl font-bold text-white">
              {isLoading ? "—" : stat.value}
            </p>
          </div>
        ))}
      </section>

      {/* Document library */}
      <section className="overflow-hidden rounded-2xl border border-white/[0.07] bg-[#101A30]/80 shadow-xl shadow-black/10">
        {/* Library header */}
        <div className="flex flex-col justify-between gap-4 border-b border-white/[0.07] p-5 sm:flex-row sm:items-center sm:p-6">
          <div>
            <div className="flex items-center gap-3">
              <h2 className="text-lg font-semibold text-white">
                Your documents
              </h2>

              {!isLoading && (
                <span className="rounded-full border border-white/[0.08] bg-white/[0.04] px-2.5 py-1 text-xs text-slate-400">
                  {totalDocuments}
                </span>
              )}
            </div>

            <p className="mt-1 text-xs text-slate-400">
              Access and monitor your uploaded documents.
            </p>
          </div>

          <button
            type="button"
            onClick={() => void loadDocuments()}
            disabled={isLoading}
            className="rounded-lg border border-white/10 px-4 py-2 text-sm text-slate-300 transition hover:border-blue-400/30 hover:bg-blue-500/10 hover:text-white disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isLoading ? "Refreshing..." : "↻ Refresh"}
          </button>
        </div>

        {/* Search and filters */}
        <div className="space-y-4 border-b border-white/[0.07] p-5 sm:p-6">
          {/* Search input */}
          <div className="relative max-w-xl">
            <span className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-500">
              ⌕
            </span>

            <input
              type="search"
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="Search documents by filename..."
              aria-label="Search documents by filename"
              className="w-full rounded-xl border border-white/10 bg-[#080F20]/70 py-3 pl-11 pr-11 text-sm text-white outline-none transition placeholder:text-slate-500 focus:border-blue-400/40 focus:ring-2 focus:ring-blue-400/10"
            />

            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                aria-label="Clear search"
                className="absolute right-4 top-1/2 -translate-y-1/2 text-lg text-slate-500 transition hover:text-white"
              >
                ×
              </button>
            )}
          </div>

          {/* Status filter buttons */}
          <div className="flex flex-wrap items-center gap-2">
            {statusFilters.map((filter) => {
              const isActive = statusFilter === filter.value;

              return (
                <button
                  key={filter.value}
                  type="button"
                  onClick={() => setStatusFilter(filter.value)}
                  aria-pressed={isActive}
                  className={`rounded-lg border px-3.5 py-2 text-xs font-medium transition ${
                    isActive
                      ? "border-blue-400/30 bg-blue-500/15 text-blue-200"
                      : "border-white/[0.07] bg-white/[0.02] text-slate-400 hover:border-white/15 hover:bg-white/[0.05] hover:text-white"
                  }`}
                >
                  {filter.label}
                </button>
              );
            })}
          </div>

          {/* Result count */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs text-slate-500">
              Showing{" "}
              <span className="font-semibold text-slate-300">
                {filteredDocuments.length}
              </span>{" "}
              of{" "}
              <span className="font-semibold text-slate-300">
                {totalDocuments}
              </span>{" "}
              documents
            </p>

            {(searchQuery || statusFilter !== "all") && (
              <button
                type="button"
                onClick={() => {
                  setSearchQuery("");
                  setStatusFilter("all");
                }}
                className="text-xs font-medium text-blue-300 transition hover:text-blue-200"
              >
                Clear filters
              </button>
            )}
          </div>
        </div>

        {/* Loading state */}
        {isLoading ? (
          <div className="flex min-h-72 items-center justify-center">
            <div className="text-center">
              <div className="mx-auto h-9 w-9 animate-spin rounded-full border-2 border-blue-400/20 border-t-blue-400" />

              <p className="mt-4 text-sm text-slate-400">
                Loading your documents...
              </p>
            </div>
          </div>
        ) : error ? (
          /* Error state */
          <div className="px-6 py-20 text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-rose-400/15 bg-rose-400/10 text-2xl text-rose-300">
              !
            </div>

            <h3 className="mt-4 text-base font-semibold text-white">
              Unable to load documents
            </h3>

            <p className="mt-2 text-sm text-rose-300">{error}</p>

            <button
              type="button"
              onClick={() => void loadDocuments()}
              className="mt-5 rounded-lg bg-blue-500/15 px-4 py-2 text-sm font-medium text-blue-300 transition hover:bg-blue-500/25"
            >
              Try again
            </button>
          </div>
        ) : documents.length === 0 ? (
          /* No documents in the account */
          <div className="flex min-h-[340px] flex-col items-center justify-center px-6 py-16 text-center">
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl border border-blue-400/15 bg-blue-500/10 text-3xl text-blue-300">
              ▤
            </div>

            <h3 className="mt-5 text-lg font-semibold text-white">
              Your library is empty
            </h3>

            <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-slate-400">
              Your uploaded documents will appear here. Add your first PDF
              to start building your searchable knowledge workspace.
            </p>

            <div className="mt-6 flex items-center gap-2 text-xs text-slate-500">
              <span className="text-blue-300">PDF</span>
              <span>•</span>
              <span>Maximum file size: 10 MB</span>
              <span>•</span>
              <span>Secure storage</span>
            </div>
          </div>
        ) : filteredDocuments.length === 0 ? (
          /* No search/filter matches */
          <div className="flex min-h-[300px] flex-col items-center justify-center px-6 py-16 text-center">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.04] text-2xl text-slate-400">
              ⌕
            </div>

            <h3 className="mt-5 text-lg font-semibold text-white">
              No matching documents
            </h3>

            <p className="mt-2 max-w-md text-sm leading-relaxed text-slate-400">
              We couldn't find any documents matching your search or selected
              status filter.
            </p>

            <button
              type="button"
              onClick={() => {
                setSearchQuery("");
                setStatusFilter("all");
              }}
              className="mt-5 rounded-lg border border-blue-400/20 bg-blue-500/10 px-4 py-2 text-sm font-medium text-blue-300 transition hover:bg-blue-500/20"
            >
              Clear filters
            </button>
          </div>
        ) : (
          /* Document table */
          <div className="overflow-x-auto">
            <table className="w-full min-w-[850px] text-left">
              <thead>
                <tr className="border-b border-white/[0.06] text-xs uppercase tracking-wider text-slate-500">
                  <th className="px-6 py-4 font-medium">Document</th>
                  <th className="px-6 py-4 font-medium">Size</th>
                  <th className="px-6 py-4 font-medium">Ownership</th>
                  <th className="px-6 py-4 font-medium">Uploaded</th>
                  <th className="px-6 py-4 font-medium">Status</th>
                  <th className="px-6 py-4 text-right font-medium">
                    Actions
                  </th>
                </tr>
              </thead>

              <tbody className="divide-y divide-white/[0.05]">
                {filteredDocuments.map((document: DocumentItem) => (
                  <tr
                    key={document.id}
                    className="transition hover:bg-white/[0.025]"
                  >
                    <td className="px-6 py-5">
                      <div className="flex items-center gap-3">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-rose-400/15 bg-rose-400/10 text-sm font-bold text-rose-300">
                          PDF
                        </div>

                        <div className="min-w-0">
                          <p className="max-w-xs truncate text-sm font-medium text-white">
                            {document.filename}
                          </p>

                          <p className="mt-1 text-xs text-slate-500">
                            Document #{document.id}
                          </p>
                        </div>
                      </div>
                    </td>

                    <td className="px-6 py-5 text-sm text-slate-400">
                      {formatFileSize(document.file_size)}
                    </td>

                    <td className="px-6 py-5 text-sm capitalize text-slate-400">
                      {document.ownership_type.replaceAll("_", " ")}
                    </td>

                    <td className="px-6 py-5 text-sm text-slate-400">
                      {formatDate(document.created_at)}
                    </td>

                    <td className="px-6 py-5">
                      <StatusBadge status={document.status} />
                    </td>

                    <td className="px-6 py-5 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedDocument(document)}
                        className="inline-flex items-center gap-2 rounded-lg border border-indigo-400/20 bg-indigo-400/10 px-3 py-2 text-xs font-medium text-indigo-300 transition hover:border-indigo-400/40 hover:bg-indigo-400/20"
                      >
                        Manage Access
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Security footer */}
      <div className="flex items-center justify-center gap-2 text-center text-xs text-slate-500">
        <span className="text-emerald-400">●</span>
        Your documents are protected by Northstar's document access controls.
      </div>

      {/* Upload document modal */}
      {isUploadModalOpen && (
        <UploadDocumentModal
          onClose={() => setIsUploadModalOpen(false)}
          onUploadSuccess={loadDocuments}
        />
      )}

      {/* Document access modal */}
      {selectedDocument && (
        <DocumentAccessModal
          document={selectedDocument}
          onClose={() => setSelectedDocument(null)}
        />
      )}
    </div>
  );
}
