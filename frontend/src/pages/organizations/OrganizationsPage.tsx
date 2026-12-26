
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useToast } from "../../context/ToastContext";

import {
  createOrganization,
  getUserOrganizations,
  type OrganizationListItem,
} from "../../services/organizationService";

function getErrorMessage(error: unknown): string {
  const axiosError = error as {
    response?: {
      data?: {
        detail?: string;
      };
    };
  };

  return (
    axiosError.response?.data?.detail ||
    "Something went wrong. Please try again."
  );
}

export default function OrganizationsPage() {
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [organizations, setOrganizations] = useState<
    OrganizationListItem[]
  >([]);

  const [isLoading, setIsLoading] = useState(true);
  const [isCreating, setIsCreating] = useState(false);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [organizationName, setOrganizationName] = useState("");
  const [pageError, setPageError] = useState("");

  const loadOrganizations = useCallback(async () => {
    setIsLoading(true);
    setPageError("");

    try {
      const data = await getUserOrganizations();
      setOrganizations(data);
    } catch (error) {
      const message = getErrorMessage(error);
      setPageError(message);
      showToast("error", "Unable to load organizations", message);
    } finally {
      setIsLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadOrganizations();
  }, [loadOrganizations]);

  async function handleCreateOrganization(
    event: React.FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    const trimmedName = organizationName.trim();

    if (trimmedName.length < 2) {
      showToast(
        "warning",
        "Invalid organization name",
        "Organization name must contain at least 2 characters."
      );
      return;
    }

    setIsCreating(true);

    try {
      await createOrganization(trimmedName);

      showToast(
        "success",
        "Organization created",
        `${trimmedName} was created successfully.`
      );

      setOrganizationName("");
      setShowCreateModal(false);

      await loadOrganizations();
    } catch (error) {
      showToast(
        "error",
        "Organization creation failed",
        getErrorMessage(error)
      );
    } finally {
      setIsCreating(false);
    }
  }

  function closeCreateModal() {
    if (isCreating) return;

    setShowCreateModal(false);
    setOrganizationName("");
  }

  function getRoleStyles(role: string) {
    switch (role) {
      case "owner":
        return "border-purple-400/20 bg-purple-400/10 text-purple-300";
      case "admin":
        return "border-blue-400/20 bg-blue-400/10 text-blue-300";
      default:
        return "border-slate-400/20 bg-slate-400/10 text-slate-300";
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-8">
      {/* Page heading */}
      <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-blue-400">
            Workspace
          </p>

          <h1 className="mt-2 text-3xl font-bold tracking-tight text-white">
            Organizations
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Manage your organizations, teams, and shared resources.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowCreateModal(true)}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-950/30 transition hover:bg-blue-500"
        >
          <span className="text-lg">+</span>
          Create organization
        </button>
      </div>

      {/* Organization summary */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="rounded-2xl border border-white/[0.07] bg-[#0B1426] p-5">
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-400">
              Total organizations
            </p>
            <span className="text-xl text-blue-400">▦</span>
          </div>

          <p className="mt-4 text-3xl font-bold text-white">
            {isLoading ? "—" : organizations.length}
          </p>

          <p className="mt-1 text-xs text-slate-500">
            Organizations you belong to
          </p>
        </div>

        <div className="rounded-2xl border border-white/[0.07] bg-[#0B1426] p-5">
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-400">
              Organizations owned
            </p>
            <span className="text-xl text-purple-400">♧</span>
          </div>

          <p className="mt-4 text-3xl font-bold text-white">
            {isLoading
              ? "—"
              : organizations.filter(
                  (organization) => organization.role === "owner"
                ).length}
          </p>

          <p className="mt-1 text-xs text-slate-500">
            Organizations you created
          </p>
        </div>

        <div className="rounded-2xl border border-white/[0.07] bg-[#0B1426] p-5">
          <div className="flex items-center justify-between">
            <p className="text-sm text-slate-400">
              Administrator roles
            </p>
            <span className="text-xl text-emerald-400">◇</span>
          </div>

          <p className="mt-4 text-3xl font-bold text-white">
            {isLoading
              ? "—"
              : organizations.filter(
                  (organization) => organization.role === "admin"
                ).length}
          </p>

          <p className="mt-1 text-xs text-slate-500">
            Organizations you administer
          </p>
        </div>
      </div>

      {/* Organization list */}
      <section className="space-y-5">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-white">
              Your organizations
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Organizations available to your account.
            </p>
          </div>

          <button
            type="button"
            onClick={() => void loadOrganizations()}
            disabled={isLoading}
            className="rounded-lg border border-white/10 px-3 py-2 text-xs font-medium text-slate-300 transition hover:bg-white/[0.05] disabled:opacity-50"
          >
            {isLoading ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        {isLoading ? (
          <div className="rounded-2xl border border-white/[0.07] bg-[#0B1426] py-16 text-center">
            <div className="mx-auto h-8 w-8 animate-spin rounded-full border-2 border-blue-400/20 border-t-blue-400" />
            <p className="mt-4 text-sm text-slate-400">
              Loading your organizations...
            </p>
          </div>
        ) : pageError ? (
          <div className="rounded-2xl border border-red-400/20 bg-red-400/[0.05] px-6 py-10 text-center">
            <p className="font-medium text-red-300">
              Unable to load organizations
            </p>
            <p className="mt-2 text-sm text-slate-400">
              {pageError}
            </p>

            <button
              type="button"
              onClick={() => void loadOrganizations()}
              className="mt-5 rounded-lg bg-red-400/10 px-4 py-2 text-sm font-medium text-red-300 hover:bg-red-400/20"
            >
              Try again
            </button>
          </div>
        ) : organizations.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-white/10 bg-[#0B1426]/60 px-6 py-16 text-center">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl border border-blue-400/20 bg-blue-400/10 text-3xl text-blue-300">
              ♧
            </div>

            <h3 className="mt-5 text-lg font-semibold text-white">
              No organizations yet
            </h3>

            <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-slate-400">
              Create your first organization to start managing team
              members and shared documents in Northstar.
            </p>

            <button
              type="button"
              onClick={() => setShowCreateModal(true)}
              className="mt-6 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-blue-500"
            >
              Create your first organization
            </button>
          </div>
        ) : (
          <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
            {organizations.map((organization) => (
              <button
                type="button"
                key={organization.id}
                onClick={() =>
                  navigate(`/organizations/${organization.id}`)
                }
                aria-label={`Open ${organization.name} organization`}
                className="group w-full rounded-2xl border border-white/[0.07] bg-[#0B1426] p-5 text-left transition hover:border-blue-400/25 hover:bg-[#0D192E] focus:outline-none focus:ring-2 focus:ring-blue-400/50"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-blue-400/20 bg-blue-400/10 text-xl font-bold text-blue-300">
                    {organization.name.charAt(0).toUpperCase()}
                  </div>

                  <span
                    className={`rounded-full border px-3 py-1 text-[10px] font-semibold uppercase tracking-wide ${getRoleStyles(
                      organization.role
                    )}`}
                  >
                    {organization.role}
                  </span>
                </div>

                <h3 className="mt-5 truncate text-lg font-semibold text-white">
                  {organization.name}
                </h3>

                <p className="mt-1 truncate text-xs text-slate-500">
                  {organization.slug}
                </p>

                <div className="mt-5 flex items-center justify-between border-t border-white/[0.07] pt-4">
                  <span className="flex items-center gap-2 text-xs text-emerald-400">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                    Active
                  </span>

                  <span className="text-xs text-blue-400 transition group-hover:text-blue-300">
                    Manage organization →
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </section>

      {/* Create organization modal */}
      {showCreateModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              closeCreateModal();
            }
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="create-organization-title"
            className="w-full max-w-md rounded-2xl border border-white/10 bg-[#0D192E] p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between">
              <div>
                <h2
                  id="create-organization-title"
                  className="text-xl font-bold text-white"
                >
                  Create organization
                </h2>

                <p className="mt-2 text-sm text-slate-400">
                  Set up a workspace for your team.
                </p>
              </div>

              <button
                type="button"
                onClick={closeCreateModal}
                disabled={isCreating}
                aria-label="Close modal"
                className="rounded-lg px-2 py-1 text-xl text-slate-400 hover:bg-white/5 hover:text-white disabled:opacity-50"
              >
                ×
              </button>
            </div>

            <form
              onSubmit={handleCreateOrganization}
              className="mt-7 space-y-5"
            >
              <div>
                <label
                  htmlFor="organization-name"
                  className="mb-2 block text-sm font-medium text-slate-300"
                >
                  Organization name
                </label>

                <input
                  id="organization-name"
                  type="text"
                  value={organizationName}
                  onChange={(event) =>
                    setOrganizationName(event.target.value)
                  }
                  placeholder="e.g. Northstar Technologies"
                  minLength={2}
                  maxLength={255}
                  required
                  disabled={isCreating}
                  autoFocus
                  className="w-full rounded-xl border border-white/10 bg-[#080F20] px-4 py-3 text-sm text-white outline-none transition placeholder:text-slate-600 focus:border-blue-400/50 focus:ring-2 focus:ring-blue-400/10 disabled:opacity-50"
                />

                <p className="mt-2 text-xs text-slate-500">
                  You will automatically become the owner.
                </p>
              </div>

              <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
                <button
                  type="button"
                  onClick={closeCreateModal}
                  disabled={isCreating}
                  className="rounded-xl border border-white/10 px-5 py-3 text-sm font-medium text-slate-300 transition hover:bg-white/[0.05] disabled:opacity-50"
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  disabled={isCreating || organizationName.trim().length < 2}
                  className="rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {isCreating ? "Creating..." : "Create organization"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
