import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate, useOutletContext, useParams } from "react-router-dom";

import { useToast } from "../../context/ToastContext";
import {
  deactivateOrganization,
  getOrganizationSettings,
  updateOrganizationName,
  type OrganizationListItem,
  type OrganizationSettings,
} from "../../services/organizationService";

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

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleDateString(undefined, {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export default function OrganizationSettingsPage() {
  const { organization } =
    useOutletContext<OrganizationOutletContext>();

  const { organizationId } = useParams<{ organizationId: string }>();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const id = Number(organizationId);
  const isOwner = organization.role === "owner";

  const [settings, setSettings] = useState<OrganizationSettings | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState("");

  const [name, setName] = useState("");
  const [savingName, setSavingName] = useState(false);
  const [deactivating, setDeactivating] = useState(false);

  const loadSettings = useCallback(async () => {
    try {
      setLoading(true);
      setPageError("");

      const response = await getOrganizationSettings(id);

      setSettings(response);
      setName(response.name);
    } catch (error) {
      setPageError(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  const handleRename = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const normalizedName = name.trim();

    if (normalizedName.length < 2 || normalizedName.length > 255) {
      showToast(
        "error",
        "Invalid organization name",
        "The name must contain between 2 and 255 characters."
      );
      return;
    }

    if (normalizedName === settings?.name) {
      showToast(
        "error",
        "No changes detected",
        "Enter a different organization name."
      );
      return;
    }

    try {
      setSavingName(true);

      const response = await updateOrganizationName(id, normalizedName);

      setSettings(response);
      setName(response.name);

      showToast(
        "success",
        "Organization renamed",
        "The organization name was updated successfully."
      );
    } catch (error) {
      showToast(
        "error",
        "Could not rename organization",
        getErrorMessage(error)
      );
    } finally {
      setSavingName(false);
    }
  };

  const handleDeactivate = async () => {
    const confirmed = window.confirm(
      `Are you sure you want to deactivate "${settings?.name ?? organization.name}"?\n\nThe organization will become unavailable to its members. This action should only be taken if you are certain.`
    );

    if (!confirmed) return;

    try {
      setDeactivating(true);

      await deactivateOrganization(id);

      showToast(
        "success",
        "Organization deactivated",
        "The organization has been deactivated."
      );

      navigate("/organizations", { replace: true });
    } catch (error) {
      showToast(
        "error",
        "Could not deactivate organization",
        getErrorMessage(error)
      );

      setDeactivating(false);
    }
  };

  if (loading && !settings) {
    return (
      <div className="flex min-h-64 flex-col items-center justify-center gap-3">
        <div className="h-7 w-7 animate-spin rounded-full border-2 border-slate-700 border-t-blue-500" />
        <p className="text-sm text-slate-400">
          Loading organization settings...
        </p>
      </div>
    );
  }

  if (pageError && !settings) {
    return (
      <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-5">
        <p className="text-sm text-red-300">{pageError}</p>

        <button
          type="button"
          onClick={() => void loadSettings()}
          className="mt-3 text-sm font-medium text-red-300 underline hover:text-red-200"
        >
          Try again
        </button>
      </div>
    );
  }

  if (!settings) return null;

  return (
    <div className="min-w-0 space-y-6">
      {/* Page heading */}
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-white">
            Organization Settings
          </h2>

          <p className="mt-1.5 text-sm text-slate-400">
            View and manage settings for {settings.name}.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadSettings()}
          disabled={loading}
          className="inline-flex w-fit items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm font-medium text-slate-300 transition hover:border-slate-600 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span aria-hidden="true">↻</span>
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </header>

      {pageError && (
        <div className="rounded-lg border border-red-500/20 bg-red-500/5 p-3 text-sm text-red-300">
          {pageError}
        </div>
      )}

      {/* Organization information */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <div className="mb-5">
          <h3 className="text-base font-semibold text-white">
            Organization information
          </h3>

          <p className="mt-1 text-xs text-slate-400">
            Basic information about this organization.
          </p>
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <p className="text-xs font-medium text-slate-500">
              Organization name
            </p>
            <p className="mt-1.5 text-sm font-semibold text-white">
              {settings.name}
            </p>
          </div>

          <div>
            <p className="text-xs font-medium text-slate-500">
              Organization slug
            </p>
            <p className="mt-1.5 break-all font-mono text-sm text-slate-300">
              {settings.slug}
            </p>
          </div>

          <div>
            <p className="text-xs font-medium text-slate-500">
              Organization ID
            </p>
            <p className="mt-1.5 text-sm text-slate-300">
              {settings.id}
            </p>
          </div>

          <div>
            <p className="text-xs font-medium text-slate-500">
              Created on
            </p>
            <p className="mt-1.5 text-sm text-slate-300">
              {formatDate(settings.created_at)}
            </p>
          </div>

          <div>
            <p className="text-xs font-medium text-slate-500">
              Your role
            </p>
            <span className="mt-1.5 inline-flex rounded-full border border-blue-500/20 bg-blue-500/10 px-3 py-1 text-xs font-semibold capitalize text-blue-300">
              {settings.role}
            </span>
          </div>

          <div>
            <p className="text-xs font-medium text-slate-500">
              Organization status
            </p>
            <span
              className={`mt-1.5 inline-flex rounded-full border px-3 py-1 text-xs font-semibold ${
                settings.is_active
                  ? "border-green-500/20 bg-green-500/10 text-green-300"
                  : "border-red-500/20 bg-red-500/10 text-red-300"
              }`}
            >
              {settings.is_active ? "Active" : "Inactive"}
            </span>
          </div>
        </div>
      </section>

      {/* Rename organization */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <div className="mb-5">
          <h3 className="text-base font-semibold text-white">
            Organization name
          </h3>

          <p className="mt-1 text-xs text-slate-400">
            Change the display name of your organization.
          </p>
        </div>

        {isOwner ? (
          <form onSubmit={handleRename} className="space-y-3">
            <label
              htmlFor="organization-name"
              className="block text-xs font-medium text-slate-400"
            >
              New organization name
            </label>

            <div className="flex flex-col gap-3 sm:flex-row">
              <input
                id="organization-name"
                type="text"
                minLength={2}
                maxLength={255}
                required
                value={name}
                onChange={(event) => setName(event.target.value)}
                disabled={savingName || deactivating}
                className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-white outline-none transition placeholder:text-slate-500 focus:border-blue-500 disabled:opacity-50"
              />

              <button
                type="submit"
                disabled={
                  savingName ||
                  deactivating ||
                  !name.trim() ||
                  name.trim() === settings.name
                }
                className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {savingName ? "Saving..." : "Save changes"}
              </button>
            </div>

            <p className="text-xs text-slate-500">
              Organization names must contain between 2 and 255 characters.
            </p>
          </form>
        ) : (
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-4">
            <p className="text-sm text-slate-300">
              Only the organization owner can change its name.
            </p>
          </div>
        )}
      </section>

      {/* Deactivate organization */}
      {isOwner && (
        <section className="rounded-xl border border-red-500/20 bg-red-500/[0.03] p-5">
          <div className="mb-4">
            <h3 className="text-base font-semibold text-red-300">
              Deactivate organization
            </h3>

            <p className="mt-1 text-xs text-slate-400">
              Deactivate this organization when it is no longer required.
            </p>
          </div>

          <div className="rounded-lg border border-red-500/10 bg-slate-950/60 p-4">
            <p className="text-sm font-medium text-slate-200">
              This is a sensitive action.
            </p>

            <p className="mt-2 text-xs leading-5 text-slate-400">
              Deactivation makes the organization unavailable through normal
              active-organization access. This is not permanent deletion;
              the organization's records are retained.
            </p>

            <button
              type="button"
              onClick={() => void handleDeactivate()}
              disabled={deactivating || savingName}
              className="mt-4 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-sm font-semibold text-red-300 transition hover:bg-red-500/20 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {deactivating
                ? "Deactivating..."
                : "Deactivate organization"}
            </button>
          </div>
        </section>
      )}

      {!isOwner && (
        <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <p className="text-sm text-slate-400">
            Organization settings are managed by the organization owner.
          </p>
        </section>
      )}
    </div>
  );
}