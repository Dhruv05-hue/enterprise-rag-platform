
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getDocuments } from "../../services/documents";
import type {
  DocumentItem,
  DocumentListResponse,
} from "../../services/documents";

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(date: string): string {
  const parsedDate = new Date(date);

  if (Number.isNaN(parsedDate.getTime())) return "Unknown date";

  return parsedDate.toLocaleDateString(undefined, {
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
      return "border-red-400/20 bg-red-400/10 text-red-300";
    default:
      return "border-slate-400/20 bg-slate-400/10 text-slate-300";
  }
}


function StatCard({
  title,
  value,
  description,
  icon,
  accent,
}: {
  title: string;
  value: number;
  description: string;
  icon: string;
  accent: string;
}) {
  return (
    <div className="group relative overflow-hidden rounded-2xl border border-white/[0.08] bg-gradient-to-br from-[#16243B] to-[#101A2D] p-6 transition duration-300 hover:-translate-y-1 hover:border-blue-400/30 hover:shadow-xl hover:shadow-blue-950/20">
      <div className={`absolute -right-8 -top-8 h-28 w-28 rounded-full blur-3xl opacity-10 ${accent}`} />

      <div className="relative flex items-center justify-between">
        <p className="text-base font-medium text-slate-300">
          {title}
        </p>

        <div className={`flex h-12 w-12 items-center justify-center rounded-xl border border-white/[0.07] text-2xl ${accent}`}>
          {icon}
        </div>
      </div>

      <div className="relative mt-7">
        <p className="text-4xl font-bold tracking-tight text-white sm:text-5xl">
          {value.toLocaleString()}
        </p>

        <p className="mt-3 text-sm text-slate-400">
          {description}
        </p>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState<DocumentListResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDocuments = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await getDocuments();
      setData(response);
    } catch (err) {
      console.error("Failed to load dashboard documents:", err);

      setError(
        "We couldn't load your documents. Please check your connection and try again."
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  const documents = data?.documents ?? [];

  const processedCount = documents.filter(
  (doc) => normalizeStatus(doc.status) === "processed"
).length;

  const processingCount = documents.filter((doc) =>
    ["queued", "processing"].includes(doc.status.toLowerCase())
  ).length;

  const failedCount = documents.filter(
    (doc) => doc.status.toLowerCase() === "failed"
  ).length;

  const recentDocuments = [...documents]
    .sort(
      (a, b) =>
        new Date(b.created_at).getTime() -
        new Date(a.created_at).getTime()
    )
    .slice(0, 5);

  return (
    <div className="mx-auto max-w-[1500px] space-y-10 pb-10">

      {/* Welcome section */}
      <section className="relative overflow-hidden rounded-3xl border border-blue-400/15 bg-gradient-to-br from-[#172B4B] via-[#12213A] to-[#101A2D] px-7 py-9 sm:px-10 sm:py-11">
        <div className="absolute -right-20 -top-28 h-80 w-80 rounded-full bg-blue-500/10 blur-3xl" />
        <div className="absolute -bottom-24 right-1/3 h-60 w-60 rounded-full bg-indigo-500/[0.08] blur-3xl" />

        <div className="relative flex flex-col justify-between gap-8 lg:flex-row lg:items-center">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-blue-300/20 bg-blue-400/10 px-4 py-2 text-xs font-semibold uppercase tracking-[0.15em] text-blue-300">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              Your AI workspace
            </div>

            <h1 className="mt-6 text-4xl font-bold tracking-tight text-white sm:text-5xl lg:text-6xl">
              Welcome to{" "}
              <span className="bg-gradient-to-r from-blue-300 to-indigo-300 bg-clip-text text-transparent">
                Northstar.
              </span>
            </h1>

            <p className="mt-5 max-w-xl text-base leading-8 text-slate-300 sm:text-lg">
              Your intelligent document workspace. Upload documents,
              organize your knowledge and get meaningful answers
              powered by AI.
            </p>
          </div>

          <div className="flex shrink-0 flex-col gap-3 sm:flex-row lg:flex-col">
            <Link
              to="/documents"
              className="inline-flex items-center justify-center gap-3 rounded-xl bg-blue-500 px-7 py-4 text-base font-semibold text-white shadow-lg shadow-blue-950/40 transition hover:-translate-y-0.5 hover:bg-blue-400"
            >
              <span className="text-xl">＋</span>
              Manage Documents
            </Link>

            <Link
              to="/chat"
              className="inline-flex items-center justify-center gap-3 rounded-xl border border-white/15 bg-white/[0.05] px-7 py-4 text-base font-semibold text-slate-200 transition hover:bg-white/10"
            >
              <span className="text-xl">✦</span>
              Open AI Chat
            </Link>
          </div>
        </div>
      </section>

      {/* Statistics */}
      <section>
        <div className="mb-6 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-[0.16em] text-blue-400">
              Overview
            </p>

            <h2 className="mt-2 text-2xl font-bold text-white sm:text-3xl">
              Your Documents
            </h2>

            <p className="mt-2 text-base text-slate-400">
              Monitor your document processing activity.
            </p>
          </div>

          {isLoading && (
            <span className="text-sm font-medium text-blue-300">
              Loading statistics...
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            title="Total Documents"
            value={data?.total_documents ?? 0}
            description="Documents accessible to you"
            icon="▤"
            accent="text-blue-300 bg-blue-400/10"
          />

          <StatCard
            title="Successfully Processed"
            value={processedCount}
            description="Ready for AI-powered search"
            icon="✓"
            accent="text-emerald-300 bg-emerald-400/10"
          />

          <StatCard
            title="In Progress"
            value={processingCount}
            description="Queued or being processed"
            icon="◷"
            accent="text-amber-300 bg-amber-400/10"
          />

          <StatCard
            title="Failed Documents"
            value={failedCount}
            description="Documents requiring attention"
            icon="!"
            accent="text-red-300 bg-red-400/10"
          />
        </div>
      </section>

      {/* Error state */}
      {error && (
        <div className="flex flex-col justify-between gap-4 rounded-2xl border border-red-400/20 bg-red-400/[0.06] p-6 sm:flex-row sm:items-center">
          <div>
            <h3 className="text-base font-semibold text-red-300">
              Unable to load documents
            </h3>
            <p className="mt-2 text-sm text-slate-400">{error}</p>
          </div>

          <button
            onClick={() => void loadDocuments()}
            disabled={isLoading}
            className="rounded-xl border border-red-400/20 px-5 py-3 text-sm font-semibold text-red-300 transition hover:bg-red-400/10 disabled:opacity-50"
          >
            Try again
          </button>
        </div>
      )}

      {/* Recent documents */}
      <section className="overflow-hidden rounded-2xl border border-white/[0.08] bg-[#111C30] shadow-xl shadow-black/10">
        <div className="flex flex-col justify-between gap-4 border-b border-white/[0.07] px-6 py-6 sm:flex-row sm:items-center sm:px-8">
          <div>
            <h2 className="text-xl font-bold text-white sm:text-2xl">
              Recent Documents
            </h2>

            <p className="mt-2 text-sm text-slate-400 sm:text-base">
              Your latest uploaded files and their processing status.
            </p>
          </div>

          <Link
            to="/documents"
            className="inline-flex items-center gap-2 text-sm font-semibold text-blue-400 transition hover:text-blue-300 sm:text-base"
          >
            View all documents
            <span>→</span>
          </Link>
        </div>

        {isLoading ? (
          <div className="p-14 text-center">
            <div className="mx-auto h-8 w-8 animate-spin rounded-full border-2 border-blue-400/20 border-t-blue-400" />
            <p className="mt-5 text-base text-slate-400">
              Loading your documents...
            </p>
          </div>
        ) : error ? (
          <div className="p-12 text-center text-base text-slate-400">
            Document information is currently unavailable.
          </div>
        ) : recentDocuments.length === 0 ? (
          <div className="px-6 py-16 text-center">
            <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl border border-blue-400/15 bg-blue-500/10 text-4xl text-blue-300">
              ▤
            </div>

            <h3 className="mt-6 text-xl font-bold text-white sm:text-2xl">
              Your workspace is ready
            </h3>

            <p className="mx-auto mt-3 max-w-md text-base leading-7 text-slate-400">
              You haven't uploaded any documents yet. Add your first PDF
              and start exploring your knowledge with Northstar AI.
            </p>

            <Link
              to="/documents"
              className="mt-7 inline-flex items-center gap-2 rounded-xl bg-blue-600 px-6 py-3.5 text-base font-semibold text-white transition hover:bg-blue-500"
            >
              <span>＋</span>
              Upload your first document
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[700px] text-left">
              <thead className="border-b border-white/[0.07] bg-white/[0.025]">
                <tr className="text-xs font-semibold uppercase tracking-[0.13em] text-slate-500">
                  <th className="px-8 py-5">Document</th>
                  <th className="px-6 py-5">File Size</th>
                  <th className="px-6 py-5">Status</th>
                  <th className="px-6 py-5">Upload Date</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-white/[0.05]">
                {recentDocuments.map((document: DocumentItem) => (
                  <tr
                    key={document.id}
                    className="transition hover:bg-white/[0.035]"
                  >
                    <td className="px-8 py-5">
                      <div className="flex items-center gap-4">
                        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-blue-400/15 bg-blue-500/10 text-sm font-bold text-blue-300">
                          PDF
                        </div>

                        <span className="max-w-sm truncate text-base font-semibold text-slate-200">
                          {document.filename}
                        </span>
                      </div>
                    </td>

                    <td className="px-6 py-5 text-sm font-medium text-slate-400">
                      {formatFileSize(document.file_size)}
                    </td>

                    <td className="px-6 py-5">
                      <span
                        className={`inline-flex items-center gap-2 rounded-full border px-4 py-2 text-xs font-semibold capitalize ${getStatusStyle(document.status)}`}
                      >
                        <span className="h-1.5 w-1.5 rounded-full bg-current" />
                        {normalizeStatus(document.status) === "processed"
                        ? "Processed"
                        : document.status}
                      </span>
                    </td>

                    <td className="px-6 py-5 text-sm font-medium text-slate-400">
                      {formatDate(document.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Quick actions */}
      <section>
        <div className="mb-6">
          <p className="text-sm font-semibold uppercase tracking-[0.16em] text-blue-400">
            Get Started
          </p>

          <h2 className="mt-2 text-2xl font-bold text-white sm:text-3xl">
            Explore Northstar
          </h2>

          <p className="mt-2 text-base text-slate-400">
            Everything you need to work with your documents.
          </p>
        </div>

        <div className="grid gap-5 lg:grid-cols-2">
          <Link
            to="/documents"
            className="group relative overflow-hidden rounded-2xl border border-white/[0.08] bg-gradient-to-br from-[#172B49] to-[#111C30] p-7 transition duration-300 hover:-translate-y-1 hover:border-blue-400/30 hover:shadow-xl hover:shadow-blue-950/20 sm:p-8"
          >
            <div className="absolute -right-10 -top-10 h-40 w-40 rounded-full bg-blue-500/10 blur-3xl transition group-hover:bg-blue-500/20" />

            <div className="relative">
              <div className="flex items-center justify-between">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-blue-400/20 bg-blue-400/10 text-3xl text-blue-300">
                  ▤
                </div>

                <span className="text-2xl text-slate-500 transition group-hover:translate-x-2 group-hover:text-blue-300">
                  →
                </span>
              </div>

              <h3 className="mt-7 text-xl font-bold text-white sm:text-2xl">
                Document Management
              </h3>

              <p className="mt-3 max-w-md text-base leading-7 text-slate-400">
                Upload PDFs, organize your files, monitor ingestion and
                manage your document collection.
              </p>

              <p className="mt-6 text-sm font-semibold text-blue-300">
                Explore documents →
              </p>
            </div>
          </Link>

          <Link
            to="/chat"
            className="group relative overflow-hidden rounded-2xl border border-white/[0.08] bg-gradient-to-br from-[#242044] to-[#111C30] p-7 transition duration-300 hover:-translate-y-1 hover:border-purple-400/30 hover:shadow-xl hover:shadow-purple-950/20 sm:p-8"
          >
            <div className="absolute -right-10 -top-10 h-40 w-40 rounded-full bg-purple-500/10 blur-3xl transition group-hover:bg-purple-500/20" />

            <div className="relative">
              <div className="flex items-center justify-between">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-purple-400/20 bg-purple-400/10 text-3xl text-purple-300">
                  ✦
                </div>

                <span className="text-2xl text-slate-500 transition group-hover:translate-x-2 group-hover:text-purple-300">
                  →
                </span>
              </div>

              <h3 className="mt-7 text-xl font-bold text-white sm:text-2xl">
                AI Document Chat
              </h3>

              <p className="mt-3 max-w-md text-base leading-7 text-slate-400">
                Ask questions about your documents and receive AI-generated
                answers backed by validated citations.
              </p>

              <p className="mt-6 text-sm font-semibold text-purple-300">
                Start exploring AI →
              </p>
            </div>
          </Link>
        </div>
      </section>
    </div>
  );
}
