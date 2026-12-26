import { useCallback, useEffect, useState } from "react";
import {
  getOrganizationAuditLogs,
  type OrganizationAuditLog,
  type OrganizationAuditLogFilters,
} from "../../services/organizationAuditLogs";
import { useOutletContext } from "react-router-dom";

interface OrganizationContext {
  organization: {
    id: number;
    name: string;
    role: string;
  };
}

const PAGE_SIZE = 20;

function formatDate(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatAction(action: string): string {
  return action
    .replaceAll("_", " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

function formatDetails(details: Record<string, unknown> | null): string {
  if (!details || Object.keys(details).length === 0) {
    return "No additional details";
  }

  return Object.entries(details)
    .map(([key, value]) => {
      const formattedValue =
        typeof value === "object" && value !== null
          ? JSON.stringify(value)
          : String(value);

      return `${key.replaceAll("_", " ")}: ${formattedValue}`;
    })
    .join(" · ");
}

export default function OrganizationActivityPage() {
  const { organization } = useOutletContext<OrganizationContext>();

  const canViewActivity =
    organization.role === "owner" || organization.role === "admin";

  const [logs, setLogs] = useState<OrganizationAuditLog[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const [action, setAction] = useState("");
  const [userId, setUserId] = useState("");
  const [documentId, setDocumentId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const loadLogs = useCallback(
    async (currentSkip: number, isRefresh = false) => {
      if (!canViewActivity) return;

      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }

      setError("");

      try {
        const filters: OrganizationAuditLogFilters = {
          skip: currentSkip,
          limit: PAGE_SIZE,
        };

        if (action.trim()) filters.action = action.trim();
        if (userId.trim()) filters.user_id = Number(userId);
        if (documentId.trim()) filters.document_id = Number(documentId);
        if (startDate) filters.start_date = startDate;
        if (endDate) filters.end_date = endDate;

        const response = await getOrganizationAuditLogs(
          organization.id,
          filters
        );

        setLogs(response.items);
        setTotal(response.total);
        setSkip(response.skip);
      } catch {
        setError("Unable to load activity logs. Please try again.");
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [
      canViewActivity,
      organization.id,
      action,
      userId,
      documentId,
      startDate,
      endDate,
    ]
  );

  useEffect(() => {
    if (!canViewActivity) {
      setLoading(false);
      setLogs([]);
      setTotal(0);
      return;
    }

    void loadLogs(0);
  }, [canViewActivity, loadLogs]);

  function applyFilters() {
    setSkip(0);
    void loadLogs(0);
  }

  function clearFilters() {
    setAction("");
    setUserId("");
    setDocumentId("");
    setStartDate("");
    setEndDate("");
    setSkip(0);
  }

  const currentPage = Math.floor(skip / PAGE_SIZE) + 1;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  // Access-restricted state for regular organization members.
  if (!canViewActivity) {
    return (
      <div className="space-y-6 text-slate-100">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Activity Logs
          </h1>

          <p className="mt-1 text-sm text-slate-400">
            Track important activities and changes within this organization.
          </p>
        </div>

        <div className="flex min-h-64 flex-col items-center justify-center rounded-xl border border-slate-800 bg-slate-900/60 p-8 text-center">
          <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-xl border border-amber-500/20 bg-amber-500/10 text-2xl text-amber-300">
            🔒
          </div>

          <h2 className="text-base font-semibold text-slate-200">
            Activity Logs Restricted
          </h2>

          <p className="mt-2 max-w-md text-sm leading-relaxed text-slate-400">
            Organization activity logs are available only to organization
            owners and administrators. Contact your organization owner or
            administrator if you need access.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 text-slate-100">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Activity Logs
          </h1>

          <p className="mt-1 text-sm text-slate-400">
            Track important activities and changes within this organization.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadLogs(skip, true)}
          disabled={refreshing || loading}
          className="rounded-lg border border-slate-700 px-4 py-2 text-sm font-medium text-slate-200 transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {refreshing ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-slate-200">
            Filter activity
          </h2>

          <button
            type="button"
            onClick={clearFilters}
            className="text-xs font-medium text-indigo-400 hover:text-indigo-300"
          >
            Clear filters
          </button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
          <label className="space-y-1.5">
            <span className="text-xs text-slate-400">Action</span>
            <input
              value={action}
              onChange={(event) => setAction(event.target.value)}
              placeholder="Exact action name"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
            />
          </label>

          <label className="space-y-1.5">
            <span className="text-xs text-slate-400">User ID</span>
            <input
              type="number"
              min="1"
              value={userId}
              onChange={(event) => setUserId(event.target.value)}
              placeholder="Filter by user ID"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
            />
          </label>

          <label className="space-y-1.5">
            <span className="text-xs text-slate-400">Document ID</span>
            <input
              type="number"
              min="1"
              value={documentId}
              onChange={(event) => setDocumentId(event.target.value)}
              placeholder="Filter by document ID"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
            />
          </label>

          <label className="space-y-1.5">
            <span className="text-xs text-slate-400">Start date</span>
            <input
              type="date"
              value={startDate}
              max={endDate || undefined}
              onChange={(event) => setStartDate(event.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
            />
          </label>

          <label className="space-y-1.5">
            <span className="text-xs text-slate-400">End date</span>
            <input
              type="date"
              value={endDate}
              min={startDate || undefined}
              onChange={(event) => setEndDate(event.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
            />
          </label>

          <div className="flex items-end">
            <button
              type="button"
              onClick={applyFilters}
              disabled={loading || refreshing}
              className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-indigo-500 disabled:opacity-50"
            >
              Apply filters
            </button>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-100">
            Organization activity
          </h2>

          <p className="mt-1 text-xs text-slate-400">
            {total} {total === 1 ? "event" : "events"} found
          </p>
        </div>

        <span className="rounded-full border border-slate-700 px-3 py-1 text-xs text-slate-400">
          Page {currentPage} of {totalPages}
        </span>
      </div>

      {loading ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-10 text-center text-sm text-slate-400">
          Loading activity logs...
        </div>
      ) : error ? (
        <div className="rounded-xl border border-red-900/60 bg-red-950/20 p-5 text-sm text-red-300">
          <p>{error}</p>

          <button
            type="button"
            onClick={() => void loadLogs(skip)}
            className="mt-3 font-medium underline"
          >
            Try again
          </button>
        </div>
      ) : logs.length === 0 ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-10 text-center">
          <p className="text-sm font-medium text-slate-200">
            No activity found
          </p>

          <p className="mt-1 text-xs text-slate-500">
            Activities will appear here when organization actions are recorded.
          </p>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/40">
          <div className="divide-y divide-slate-800">
            {logs.map((log) => (
              <article
                key={log.id}
                className="p-4 transition hover:bg-slate-900/80"
              >
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-md border border-indigo-500/20 bg-indigo-500/10 px-2 py-1 text-xs font-semibold text-indigo-300">
                        {formatAction(log.action)}
                      </span>

                      <span className="text-xs text-slate-500">
                        Log #{log.id}
                      </span>
                    </div>

                    <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
                      <span>
                        Actor:{" "}
                        <span className="text-slate-200">
                          {log.user_id === null
                            ? "System"
                            : `User #${log.user_id}`}
                        </span>
                      </span>

                      {log.resource_type && (
                        <span>
                          Resource:{" "}
                          <span className="text-slate-200">
                            {log.resource_type}
                            {log.resource_id ? ` #${log.resource_id}` : ""}
                          </span>
                        </span>
                      )}

                      {log.document_id !== null && (
                        <span>
                          Document:{" "}
                          <span className="text-slate-200">
                            #{log.document_id}
                          </span>
                        </span>
                      )}
                    </div>

                    <p className="mt-3 break-words text-sm leading-relaxed text-slate-300">
                      {formatDetails(log.details)}
                    </p>
                  </div>

                  <time
                    dateTime={log.created_at}
                    className="shrink-0 text-xs text-slate-500"
                  >
                    {formatDate(log.created_at)}
                  </time>
                </div>
              </article>
            ))}
          </div>
        </div>
      )}

      {!loading && !error && total > 0 && (
        <div className="flex items-center justify-between gap-3">
          <p className="text-xs text-slate-500">
            Showing {skip + 1}–{Math.min(skip + logs.length, total)} of {total}
          </p>

          <div className="flex gap-2">
            <button
              type="button"
              disabled={skip === 0 || loading}
              onClick={() => {
                const nextSkip = Math.max(0, skip - PAGE_SIZE);
                setSkip(nextSkip);
                void loadLogs(nextSkip);
              }}
              className="rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Previous
            </button>

            <button
              type="button"
              disabled={skip + PAGE_SIZE >= total || loading}
              onClick={() => {
                const nextSkip = skip + PAGE_SIZE;
                setSkip(nextSkip);
                void loadLogs(nextSkip);
              }}
              className="rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}