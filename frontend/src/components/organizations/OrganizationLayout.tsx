
import { useCallback, useEffect, useState } from "react";
import {
  NavLink,
  Outlet,
  useNavigate,
  useParams,
} from "react-router-dom";

import {
  getUserOrganizations,
  type OrganizationListItem,
} from "../../services/organizationService";

function getRoleStyles(role: string): string {
  switch (role) {
    case "owner":
      return "border-purple-500/20 bg-purple-500/10 text-purple-300";
    case "admin":
      return "border-blue-500/20 bg-blue-500/10 text-blue-300";
    default:
      return "border-slate-700 bg-slate-800 text-slate-300";
  }
}

const navigationItems = [
  {
    label: "Overview",
    path: "overview",
    icon: "◫",
  },
  {
    label: "AI Chat",
    path: "chat",
    icon: "✧",
  },
  {
    label: "Documents",
    path: "documents",
    icon: "▤",
  },
  {
    label: "Members",
    path: "members",
    icon: "♙",
  },
  {
    label: "Permissions",
    path: "permissions",
    icon: "⬡",
  },
  {
    label: "Activity Logs",
    path: "activity",
    icon: "◷",
  },
  {
    label: "Settings",
    path: "settings",
    icon: "⚙",
  },
];

export default function OrganizationLayout() {
  const { organizationId } = useParams<{ organizationId: string }>();
  const navigate = useNavigate();

  const parsedOrganizationId = Number(organizationId);

  const [organization, setOrganization] =
    useState<OrganizationListItem | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadOrganization = useCallback(async () => {
    if (
      !Number.isInteger(parsedOrganizationId) ||
      parsedOrganizationId <= 0
    ) {
      setOrganization(null);
      setError("Invalid organization ID.");
      setLoading(false);
      return;
    }

    try {
      setLoading(true);
      setError("");

      const organizations = await getUserOrganizations();

      const currentOrganization = organizations.find(
        (item) => item.id === parsedOrganizationId
      );

      if (!currentOrganization) {
        setOrganization(null);
        setError("Organization not found or you do not have access.");
        return;
      }

      setOrganization(currentOrganization);
    } catch (err) {
      const apiError = err as {
        response?: { data?: { detail?: string } };
        message?: string;
      };

      setError(
        apiError.response?.data?.detail ||
          apiError.message ||
          "Unable to load organization."
      );
    } finally {
      setLoading(false);
    }
  }, [parsedOrganizationId]);

  useEffect(() => {
    void loadOrganization();
  }, [loadOrganization]);

  if (loading) {
    return (
      <div className="flex min-h-[400px] items-center justify-center">
        <div className="text-center">
          <div className="mx-auto mb-4 h-8 w-8 animate-spin rounded-full border-2 border-slate-700 border-t-blue-500" />
          <p className="text-sm text-slate-400">
            Loading organization workspace...
          </p>
        </div>
      </div>
    );
  }

  if (error || !organization) {
    return (
      <div className="w-full p-6 sm:p-8">
        <button
          type="button"
          onClick={() => navigate("/organizations")}
          className="mb-6 text-sm font-medium text-blue-400 transition hover:text-blue-300"
        >
          ← Back to organizations
        </button>

        <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-6 text-sm text-red-300">
          {error || "Organization not found."}
        </div>
      </div>
    );
  }

  return (
    <div className="w-full min-w-0 max-w-none p-4 sm:p-6 xl:p-8">
      {/* Organization header */}
      <header className="mb-6">
        <button
          type="button"
          onClick={() => navigate("/organizations")}
          className="mb-5 inline-flex items-center gap-2 text-sm font-medium text-slate-400 transition hover:text-white"
        >
          <span aria-hidden="true">←</span>
          All organizations
        </button>

        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          {/* Organization identity */}
          <div className="flex min-w-0 items-center gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-blue-500/20 bg-blue-500/10 text-xl font-bold text-blue-400">
              {organization.name.charAt(0).toUpperCase()}
            </div>

            <div className="min-w-0">
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-blue-400">
                Organization workspace
              </p>

              <h1 className="mt-1 truncate text-2xl font-bold tracking-tight text-white sm:text-3xl">
                {organization.name}
              </h1>
            </div>
          </div>

          {/* Current user role */}
          <span
            className={`w-fit shrink-0 rounded-full border px-4 py-2 text-xs font-bold uppercase tracking-wide ${getRoleStyles(
              organization.role
            )}`}
          >
            {organization.role}
          </span>
        </div>

        <p className="mt-3 text-sm text-slate-400">
          Manage your organization, team and shared resources.
        </p>
      </header>

      {/* Horizontal organization navigation */}
      <nav
        aria-label="Organization navigation"
        className="mb-7 border-b border-slate-800"
      >
        <div className="-mb-px flex gap-1 overflow-x-auto pb-px [scrollbar-width:thin]">
          {navigationItems.map((item) => (
            <NavLink
              key={item.path}
              to={`/organizations/${parsedOrganizationId}/${item.path}`}
              className={({ isActive }) =>
                `inline-flex shrink-0 items-center gap-2.5 border-b-2 px-4 py-4 text-sm font-semibold transition-all duration-200 ${
                  isActive
                    ? "border-blue-500 bg-blue-500/[0.06] text-blue-400"
                    : "border-transparent text-slate-400 hover:border-slate-600 hover:text-white"
                }`
              }
            >
              <span className="text-base" aria-hidden="true">
                {item.icon}
              </span>

              <span>{item.label}</span>
            </NavLink>
          ))}
        </div>
      </nav>

      {/* Active organization module */}
      <main className="min-w-0 w-full">
        <Outlet context={{ organization }} />
      </main>
    </div>
  );
}
