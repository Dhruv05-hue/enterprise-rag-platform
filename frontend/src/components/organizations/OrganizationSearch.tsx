
import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { getOrganizationMembers } from "../../services/organizationService";
import { getOrganizationDocuments } from "../../services/organizationDocuments";

import type { OrganizationMember } from "../../services/organizationService";
import type { OrganizationDocumentItem } from "../../services/organizationDocuments";

export default function OrganizationSearch() {
  const { organizationId } = useParams<{ organizationId: string }>();
  const navigate = useNavigate();

  const id = Number(organizationId);

  const [query, setQuery] = useState("");
  const [members, setMembers] = useState<OrganizationMember[]>([]);
  const [documents, setDocuments] = useState<OrganizationDocumentItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);
  const [error, setError] = useState("");

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const normalizedQuery = query.trim().toLowerCase();

    if (!normalizedQuery) {
      setMembers([]);
      setDocuments([]);
      setSearched(false);
      setError("");
      return;
    }

    if (!Number.isInteger(id) || id <= 0) {
      setError("Invalid organization ID.");
      return;
    }

    try {
      setLoading(true);
      setError("");

      const [memberResponse, documentResponse] = await Promise.all([
        getOrganizationMembers(id),
        getOrganizationDocuments(id),
      ]);

      setMembers(
        memberResponse.filter((member) =>
          member.email.toLowerCase().includes(normalizedQuery)
        )
      );

      setDocuments(
        documentResponse.documents.filter((document) =>
          document.filename.toLowerCase().includes(normalizedQuery)
        )
      );

      setSearched(true);
    } catch (err) {
      const apiError = err as {
        response?: { data?: { detail?: string } };
        message?: string;
      };

      setError(
        apiError.response?.data?.detail ||
          apiError.message ||
          "Unable to search organization resources."
      );

      setMembers([]);
      setDocuments([]);
      setSearched(false);
    } finally {
      setLoading(false);
    }
  }

  function clearSearch() {
    setQuery("");
    setMembers([]);
    setDocuments([]);
    setSearched(false);
    setError("");
  }

  const totalResults = members.length + documents.length;

  return (
    <section className="relative rounded-2xl border border-slate-800 bg-slate-900/70 p-5 sm:p-6">
      <div className="mb-4">
        <h2 className="text-lg font-bold text-white">
          Search organization
        </h2>

        <p className="mt-1 text-sm text-slate-400">
          Find documents and members in this organization.
        </p>
      </div>

      <form
        onSubmit={handleSearch}
        className="flex flex-col gap-3 sm:flex-row"
      >
        <div className="relative min-w-0 flex-1">
          <span className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-lg text-slate-500">
            ⌕
          </span>

          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search document names or member emails..."
            className="w-full rounded-xl border border-slate-700 bg-slate-950 py-4 pl-12 pr-4 text-base text-white outline-none transition placeholder:text-slate-500 focus:border-blue-500"
          />
        </div>

        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="rounded-xl bg-blue-600 px-7 py-4 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? "Searching..." : "Search"}
        </button>

        {searched && (
          <button
            type="button"
            onClick={clearSearch}
            className="rounded-xl border border-slate-700 px-5 py-4 text-sm font-medium text-slate-300 transition hover:bg-slate-800"
          >
            Clear
          </button>
        )}
      </form>

      {error && (
        <div className="mt-4 rounded-xl border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-300">
          {error}
        </div>
      )}

      {searched && !loading && !error && (
        <div className="mt-6 space-y-6">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-white">
              Search results
            </h3>

            <span className="text-sm text-slate-400">
              {totalResults} results
            </span>
          </div>

          {documents.length > 0 && (
            <div>
              <h4 className="mb-3 text-sm font-bold uppercase tracking-wider text-slate-400">
                Documents ({documents.length})
              </h4>

              <div className="space-y-2">
                {documents.map((document) => (
                  <button
                    key={document.id}
                    type="button"
                    onClick={() => navigate(
                      `/organizations/${id}/documents`
                    )}
                    className="flex w-full items-center gap-4 rounded-xl border border-slate-800 bg-slate-950/50 p-4 text-left transition hover:border-blue-500/30 hover:bg-slate-800/70"
                  >
                    <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-slate-800 text-xl">
                      📄
                    </span>

                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold text-white">
                        {document.filename}
                      </span>

                      <span className="mt-1 block text-xs text-slate-500">
                        Document ID: {document.id}
                      </span>
                    </span>

                    <span className="text-sm text-blue-400">
                      View →
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {members.length > 0 && (
            <div>
              <h4 className="mb-3 text-sm font-bold uppercase tracking-wider text-slate-400">
                Members ({members.length})
              </h4>

              <div className="space-y-2">
                {members.map((member) => (
                  <button
                    key={member.user_id}
                    type="button"
                    onClick={() => navigate(
                      `/organizations/${id}/members`
                    )}
                    className="flex w-full items-center gap-4 rounded-xl border border-slate-800 bg-slate-950/50 p-4 text-left transition hover:border-blue-500/30 hover:bg-slate-800/70"
                  >
                    <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-slate-800 font-semibold text-blue-300">
                      {member.email.charAt(0).toUpperCase()}
                    </span>

                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold text-white">
                        {member.email}
                      </span>

                      <span className="mt-1 block text-xs capitalize text-slate-500">
                        {member.role}
                      </span>
                    </span>

                    <span className="text-sm text-blue-400">
                      View →
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {totalResults === 0 && (
            <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-8 text-center">
              <p className="text-base font-semibold text-white">
                No results found
              </p>

              <p className="mt-2 text-sm text-slate-400">
                Try another document name or member email.
              </p>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
