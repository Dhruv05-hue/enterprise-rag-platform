
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
} from "react";

import { useOutletContext, useParams } from "react-router-dom";

import { useToast } from "../../context/ToastContext";

import {
  addOrganizationMember,
  getOrganizationMembers,
  removeOrganizationMember,
  updateOrganizationMemberRole,
  type OrganizationListItem,
  type OrganizationMember,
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

export default function OrganizationMembersPage() {
  const { organization } =
    useOutletContext<OrganizationOutletContext>();

  const { organizationId } = useParams<{ organizationId: string }>();
  const id = Number(organizationId);

  const { showToast } = useToast();

  const [members, setMembers] = useState<OrganizationMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState("");

  const [email, setEmail] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  const [addingMember, setAddingMember] = useState(false);
  const [updatingUserId, setUpdatingUserId] = useState<number | null>(null);
  const [removingUserId, setRemovingUserId] = useState<number | null>(null);

  const canManageMembers =
    organization.role === "owner" || organization.role === "admin";

  const loadMembers = useCallback(async () => {
    try {
      setLoading(true);
      setPageError("");

      const response = await getOrganizationMembers(id);
      setMembers(response);
    } catch (error) {
      setPageError(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadMembers();
  }, [loadMembers]);

  const filteredMembers = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();

    if (!query) return members;

    return members.filter((member) =>
      member.email.toLowerCase().includes(query)
    );
  }, [members, searchQuery]);

  const memberCounts = useMemo(
    () => ({
      owners: members.filter((member) => member.role === "owner").length,
      admins: members.filter((member) => member.role === "admin").length,
      members: members.filter((member) => member.role === "member").length,
    }),
    [members]
  );

  const handleAddMember = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const normalizedEmail = email.trim().toLowerCase();

    if (!normalizedEmail) {
      showToast(
        "error",
        "Email required",
        "Enter the member's email address."
      );
      return;
    }

    try {
      setAddingMember(true);

      await addOrganizationMember(id, normalizedEmail);

      showToast(
        "success",
        "Member added",
        `${normalizedEmail} was added to the organization.`
      );

      setEmail("");
      await loadMembers();
    } catch (error) {
      showToast(
        "error",
        "Could not add member",
        getErrorMessage(error)
      );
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

      await updateOrganizationMemberRole(id, userId, role);

      showToast(
        "success",
        "Role updated",
        "The member's role was updated."
      );

      await loadMembers();
    } catch (error) {
      showToast(
        "error",
        "Role update failed",
        getErrorMessage(error)
      );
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

      await removeOrganizationMember(id, member.user_id);

      showToast(
        "success",
        "Member removed",
        `${member.email} was removed from the organization.`
      );

      await loadMembers();
    } catch (error) {
      showToast(
        "error",
        "Could not remove member",
        getErrorMessage(error)
      );
    } finally {
      setRemovingUserId(null);
    }
  };

  return (
    <div className="min-w-0 space-y-6">

      {/* Page heading */}
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-white">
            Members
          </h2>

          <p className="mt-1.5 text-sm text-slate-400">
            Manage people and their roles in {organization.name}.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadMembers()}
          disabled={loading}
          className="inline-flex w-fit items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm font-medium text-slate-300 transition hover:border-slate-600 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span aria-hidden="true">↻</span>
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </header>

      {/* Member statistics */}
      <section className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <p className="text-xs font-medium text-slate-400">
            Total members
          </p>
          <p className="mt-2 text-2xl font-bold text-white">
            {members.length}
          </p>
        </div>

        <div className="rounded-xl border border-purple-500/10 bg-slate-900/60 p-4">
          <p className="text-xs font-medium text-slate-400">
            Owners
          </p>
          <p className="mt-2 text-2xl font-bold text-purple-300">
            {memberCounts.owners}
          </p>
        </div>

        <div className="rounded-xl border border-blue-500/10 bg-slate-900/60 p-4">
          <p className="text-xs font-medium text-slate-400">
            Admins
          </p>
          <p className="mt-2 text-2xl font-bold text-blue-300">
            {memberCounts.admins}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <p className="text-xs font-medium text-slate-400">
            Members
          </p>
          <p className="mt-2 text-2xl font-bold text-slate-300">
            {memberCounts.members}
          </p>
        </div>
      </section>

      {/* Add member */}
      {canManageMembers && (
        <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 sm:p-5">
          <div className="mb-4">
            <h3 className="text-base font-semibold text-white">
              Add organization member
            </h3>

            <p className="mt-1 text-xs text-slate-400">
              Add an existing Northstar user using their registered email.
            </p>
          </div>

          <form
            onSubmit={handleAddMember}
            className="flex flex-col gap-3 sm:flex-row"
          >
            <input
              type="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="Enter registered email address"
              disabled={addingMember}
              className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-white outline-none transition placeholder:text-slate-500 focus:border-blue-500 disabled:opacity-50"
            />

            <button
              type="submit"
              disabled={addingMember}
              className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {addingMember ? "Adding member..." : "+ Add member"}
            </button>
          </form>
        </section>
      )}

      {/* Member directory */}
      <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/60">

        {/* Directory heading and search */}
        <div className="flex flex-col justify-between gap-4 border-b border-slate-800 p-4 sm:flex-row sm:items-center sm:p-5">
          <div>
            <h3 className="text-base font-semibold text-white">
              Member directory
            </h3>

            <p className="mt-1 text-xs text-slate-500">
              {searchQuery.trim()
                ? `${filteredMembers.length} of ${members.length} members`
                : `${members.length} organization members`}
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
              placeholder="Search by email..."
              aria-label="Search organization members"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2.5 pl-9 pr-10 text-sm text-white outline-none transition placeholder:text-slate-500 focus:border-blue-500"
            />

            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                aria-label="Clear member search"
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 transition hover:text-white"
              >
                ×
              </button>
            )}
          </div>
        </div>

        {/* Error state */}
        {pageError && (
          <div className="m-4 rounded-lg border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-300">
            <p>{pageError}</p>

            <button
              type="button"
              onClick={() => void loadMembers()}
              className="mt-2 font-medium underline hover:text-red-200"
            >
              Try again
            </button>
          </div>
        )}

        {/* Initial loading */}
        {loading && members.length === 0 ? (
          <div className="flex min-h-48 flex-col items-center justify-center gap-3 p-8 text-center">
            <div className="h-7 w-7 animate-spin rounded-full border-2 border-slate-700 border-t-blue-500" />
            <p className="text-sm text-slate-400">
              Loading organization members...
            </p>
          </div>
        ) : members.length === 0 && !pageError ? (
          /* Empty member list */
          <div className="flex min-h-48 flex-col items-center justify-center p-8 text-center">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl border border-slate-700 bg-slate-800 text-xl text-slate-400">
              <span aria-hidden="true">♙</span>
            </div>

            <p className="text-sm font-semibold text-slate-300">
              No organization members found
            </p>

            <p className="mt-2 max-w-sm text-xs text-slate-500">
              Add an existing Northstar user to start collaborating.
            </p>
          </div>
        ) : filteredMembers.length === 0 && !pageError ? (
          /* No search matches */
          <div className="flex min-h-40 flex-col items-center justify-center p-8 text-center">
            <p className="text-sm font-medium text-slate-300">
              No matching members found.
            </p>

            <p className="mt-2 text-xs text-slate-500">
              Try searching with another email address.
            </p>

            <button
              type="button"
              onClick={() => setSearchQuery("")}
              className="mt-3 text-xs font-medium text-blue-400 transition hover:text-blue-300"
            >
              Clear search
            </button>
          </div>
        ) : (
          /* Member rows */
          <div className="divide-y divide-slate-800">
            {filteredMembers.map((member) => {
              const isOwner = member.role === "owner";
              const isUpdating = updatingUserId === member.user_id;
              const isRemoving = removingUserId === member.user_id;
              const isBusy = isUpdating || isRemoving;

              return (
                <article
                  key={member.user_id}
                  className="flex flex-col justify-between gap-4 px-4 py-4 transition hover:bg-slate-800/30 sm:flex-row sm:items-center sm:px-5"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-blue-500/20 bg-blue-500/10 text-sm font-bold text-blue-300">
                      {member.email.charAt(0).toUpperCase()}
                    </div>

                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-white">
                        {member.email}
                      </p>

                      <p className="mt-1 text-xs text-slate-500">
                        User ID: {member.user_id}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 sm:justify-end">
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
                          disabled={isBusy}
                          onChange={(event) =>
                            void handleRoleChange(
                              member.user_id,
                              event.target.value as "admin" | "member"
                            )
                          }
                          aria-label={`Role for ${member.email}`}
                          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 outline-none transition focus:border-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          <option value="member">Member</option>
                          <option value="admin">Admin</option>
                        </select>

                        <button
                          type="button"
                          onClick={() => void handleRemoveMember(member)}
                          disabled={isBusy}
                          className="rounded-lg border border-red-500/30 px-3 py-2 text-xs font-medium text-red-300 transition hover:bg-red-500/10 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          {isRemoving ? "Removing..." : "Remove"}
                        </button>
                      </>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}

        {/* Directory footer */}
        <div className="border-t border-slate-800 px-4 py-3 sm:px-5">
          <p className="text-xs text-slate-500">
            Organization membership and role changes are enforced by the
            Northstar backend.
          </p>
        </div>
      </section>
    </div>
  );
}
