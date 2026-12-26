
import { useCallback, useEffect, useState } from "react";
import { useToast } from "../../context/ToastContext";
import type { DocumentItem } from "../../services/documents";
import {
  findPermissionCandidate,
  getDocumentPermissions,
  grantDocumentPermission,
  updateDocumentPermission,
  revokeDocumentPermission,
  type DocumentPermissionLevel,
  type DocumentPermissionRecord,
} from "../../services/documentPermissions";

interface DocumentAccessModalProps {
  document: DocumentItem;
  onClose: () => void;
}

function getErrorMessage(error: unknown): string {
  if (
    typeof error === "object" &&
    error !== null &&
    "response" in error
  ) {
    const response = (error as {
      response?: { data?: { detail?: unknown } };
    }).response;

    const detail = response?.data?.detail;

    if (typeof detail === "string") {
      return detail;
    }
  }

  if (error instanceof Error) {
    return error.message;
  }

  return "An unexpected error occurred. Please try again.";
}

const permissionLabels: Record<DocumentPermissionLevel, string> = {
  read: "Read",
  write: "Write",
  manage: "Manage",
};

export default function DocumentAccessModal({
  document,
  onClose,
}: DocumentAccessModalProps) {
  const { showToast } = useToast();

  const [permissions, setPermissions] = useState<
    DocumentPermissionRecord[]
  >([]);
  const [isLoading, setIsLoading] = useState(true);
  const [email, setEmail] = useState("");
  const [candidateId, setCandidateId] = useState<number | null>(null);
  const [candidateEmail, setCandidateEmail] = useState("");
  const [selectedPermission, setSelectedPermission] =
    useState<DocumentPermissionLevel>("read");
  const [permissionDrafts, setPermissionDrafts] = useState<
    Record<number, DocumentPermissionLevel>
  >({});
  const [busyAction, setBusyAction] = useState<string | null>(null);

  const loadPermissions = useCallback(async () => {
    setIsLoading(true);

    try {
      const response = await getDocumentPermissions(document.id);
      setPermissions(response.permissions);

      setPermissionDrafts(
        Object.fromEntries(
          response.permissions
            .filter((item) => item.is_active)
            .map((item) => [item.user_id, item.permission])
        )
      );
    } catch (error) {
      showToast(
        "error",
        "Unable to load permissions",
        getErrorMessage(error)
      );
    } finally {
      setIsLoading(false);
    }
  }, [document.id, showToast]);

  useEffect(() => {
    void loadPermissions();
  }, [loadPermissions]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !busyAction) {
        onClose();
      }
    }

    window.addEventListener("keydown", handleKeyDown);

    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [busyAction, onClose]);

  async function handleFindCandidate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const normalizedEmail = email.trim().toLowerCase();

    if (!normalizedEmail) {
      showToast("warning", "Email required", "Enter a recipient email address.");
      return;
    }

    setBusyAction("search");

    try {
      const candidate = await findPermissionCandidate(
        document.id,
        normalizedEmail
      );

      setCandidateId(candidate.id);
      setCandidateEmail(candidate.email);

      showToast(
        "success",
        "User found",
        `Eligible recipient: ${candidate.email}`
      );
    } catch (error) {
      setCandidateId(null);
      setCandidateEmail("");

      showToast(
        "error",
        "Recipient not found",
        getErrorMessage(error)
      );
    } finally {
      setBusyAction(null);
    }
  }

  async function handleGrantAccess() {
    if (candidateId === null) return;

    setBusyAction("grant");

    try {
      await grantDocumentPermission(
        document.id,
        candidateId,
        selectedPermission
      );

      showToast(
        "success",
        "Access granted",
        `${candidateEmail} now has ${permissionLabels[selectedPermission].toLowerCase()} access.`
      );

      setEmail("");
      setCandidateId(null);
      setCandidateEmail("");

      await loadPermissions();
    } catch (error) {
      showToast(
        "error",
        "Unable to grant access",
        getErrorMessage(error)
      );
    } finally {
      setBusyAction(null);
    }
  }

  async function handleUpdatePermission(
    userId: number,
    currentPermission: DocumentPermissionLevel
  ) {
    const nextPermission = permissionDrafts[userId];

    if (!nextPermission || nextPermission === currentPermission) return;

    setBusyAction(`update-${userId}`);

    try {
      await updateDocumentPermission(
        document.id,
        userId,
        nextPermission
      );

      showToast(
        "success",
        "Permission updated",
        `Access changed to ${permissionLabels[nextPermission]}.`
      );

      await loadPermissions();
    } catch (error) {
      showToast(
        "error",
        "Unable to update permission",
        getErrorMessage(error)
      );
    } finally {
      setBusyAction(null);
    }
  }

  async function handleRevokePermission(
    userId: number,
    recipientEmail: string
  ) {
    const confirmed = window.confirm(
      `Revoke document access for ${recipientEmail}?`
    );

    if (!confirmed) return;

    setBusyAction(`revoke-${userId}`);

    try {
      await revokeDocumentPermission(document.id, userId);

      showToast(
        "success",
        "Access revoked",
        `${recipientEmail} can no longer use this explicit permission.`
      );

      await loadPermissions();
    } catch (error) {
      showToast(
        "error",
        "Unable to revoke access",
        getErrorMessage(error)
      );
    } finally {
      setBusyAction(null);
    }
  }

  const activePermissions = permissions.filter((item) => item.is_active);
  const revokedPermissions = permissions.filter((item) => !item.is_active);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !busyAction) {
          onClose();
        }
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="document-access-title"
        className="flex max-h-[90vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-white/10 bg-[#111827] text-white shadow-2xl"
      >
        <header className="flex items-start justify-between border-b border-white/10 px-6 py-5">
          <div className="min-w-0">
            <p className="mb-1 text-xs font-medium uppercase tracking-wider text-indigo-400">
              Document access management
            </p>
            <h2
              id="document-access-title"
              className="text-xl font-semibold"
            >
              Manage access
            </h2>
            <p className="mt-1 truncate text-sm text-gray-400">
              {document.filename}
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={Boolean(busyAction)}
            aria-label="Close access management"
            className="ml-4 rounded-lg px-3 py-2 text-gray-400 transition hover:bg-white/10 hover:text-white disabled:opacity-50"
          >
            ✕
          </button>
        </header>

        <div className="flex-1 space-y-7 overflow-y-auto p-6">
          <section>
            <h3 className="mb-1 text-base font-semibold">
              Share this document
            </h3>
            <p className="mb-4 text-sm text-gray-400">
              Find an eligible Northstar user and choose their permission level.
            </p>

            <form
              onSubmit={handleFindCandidate}
              className="flex flex-col gap-3 sm:flex-row"
            >
              <input
                type="email"
                required
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value);
                  setCandidateId(null);
                  setCandidateEmail("");
                }}
                placeholder="Enter recipient email"
                className="min-w-0 flex-1 rounded-lg border border-white/10 bg-[#0b1220] px-4 py-3 text-sm text-white outline-none transition placeholder:text-gray-500 focus:border-indigo-500"
              />

              <button
                type="submit"
                disabled={busyAction !== null}
                className="rounded-lg bg-indigo-600 px-5 py-3 text-sm font-medium transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {busyAction === "search" ? "Searching..." : "Find user"}
              </button>
            </form>

            {candidateId !== null && (
              <div className="mt-4 rounded-xl border border-indigo-500/30 bg-indigo-500/10 p-4">
                <p className="text-sm font-medium text-white">
                  {candidateEmail}
                </p>

                <div className="mt-3 flex flex-col gap-3 sm:flex-row">
                  <select
                    value={selectedPermission}
                    onChange={(event) =>
                      setSelectedPermission(
                        event.target.value as DocumentPermissionLevel
                      )
                    }
                    disabled={busyAction !== null}
                    className="flex-1 rounded-lg border border-white/10 bg-[#0b1220] px-3 py-2 text-sm text-white outline-none focus:border-indigo-500"
                    aria-label="New recipient permission"
                  >
                    <option value="read">Read — View document</option>
                    <option value="write">Write — Modify document</option>
                    <option value="manage">Manage — Manage access</option>
                  </select>

                  <button
                    type="button"
                    onClick={handleGrantAccess}
                    disabled={busyAction !== null}
                    className="rounded-lg bg-emerald-600 px-5 py-2 text-sm font-medium transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {busyAction === "grant" ? "Granting..." : "Grant access"}
                  </button>
                </div>
              </div>
            )}
          </section>

          <section>
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold">Active permissions</h3>
                <p className="mt-1 text-sm text-gray-400">
                  Users with explicit access to this document.
                </p>
              </div>

              <span className="rounded-full bg-white/10 px-3 py-1 text-xs text-gray-300">
                {activePermissions.length} active
              </span>
            </div>

            {isLoading ? (
              <p className="py-8 text-center text-sm text-gray-400">
                Loading permissions...
              </p>
            ) : activePermissions.length === 0 ? (
              <div className="rounded-xl border border-dashed border-white/10 px-4 py-8 text-center">
                <p className="text-sm text-gray-300">
                  No explicit permissions have been granted.
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                {activePermissions.map((record) => {
                  const isBusy =
                    busyAction === `update-${record.user_id}` ||
                    busyAction === `revoke-${record.user_id}`;

                  return (
                    <div
                      key={record.id}
                      className="rounded-xl border border-white/10 bg-white/[0.03] p-4"
                    >
                      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-white">
                            {record.email}
                          </p>
                          <p className="mt-1 text-xs text-gray-500">
                            Granted{" "}
                            {new Date(record.created_at).toLocaleDateString()}
                          </p>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          <select
                            value={
                              permissionDrafts[record.user_id] ??
                              record.permission
                            }
                            onChange={(event) =>
                              setPermissionDrafts((previous) => ({
                                ...previous,
                                [record.user_id]: event.target
                                  .value as DocumentPermissionLevel,
                              }))
                            }
                            disabled={busyAction !== null}
                            aria-label={`Permission for ${record.email}`}
                            className="rounded-lg border border-white/10 bg-[#0b1220] px-3 py-2 text-xs text-white outline-none focus:border-indigo-500"
                          >
                            <option value="read">Read</option>
                            <option value="write">Write</option>
                            <option value="manage">Manage</option>
                          </select>

                          <button
                            type="button"
                            onClick={() =>
                              handleUpdatePermission(
                                record.user_id,
                                record.permission
                              )
                            }
                            disabled={
                              busyAction !== null ||
                              (permissionDrafts[record.user_id] ??
                                record.permission) === record.permission
                            }
                            className="rounded-lg border border-indigo-500/40 px-3 py-2 text-xs font-medium text-indigo-300 transition hover:bg-indigo-500/10 disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            {busyAction === `update-${record.user_id}`
                              ? "Saving..."
                              : "Update"}
                          </button>

                          <button
                            type="button"
                            onClick={() =>
                              handleRevokePermission(
                                record.user_id,
                                record.email
                              )
                            }
                            disabled={busyAction !== null}
                            className="rounded-lg border border-red-500/30 px-3 py-2 text-xs font-medium text-red-300 transition hover:bg-red-500/10 disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            {busyAction === `revoke-${record.user_id}`
                              ? "Revoking..."
                              : "Revoke"}
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          {revokedPermissions.length > 0 && (
            <section>
              <div className="mb-4">
                <h3 className="text-base font-semibold">Permission history</h3>
                <p className="mt-1 text-sm text-gray-400">
                  Previously granted permissions that have been revoked.
                </p>
              </div>

              <div className="space-y-2">
                {revokedPermissions.map((record) => (
                  <div
                    key={record.id}
                    className="flex flex-col gap-2 rounded-xl border border-white/10 bg-white/[0.02] p-4 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm text-gray-300">
                        {record.email}
                      </p>
                      <p className="mt-1 text-xs text-gray-500">
                        {permissionLabels[record.permission]} access
                      </p>
                    </div>

                    <span className="w-fit rounded-full bg-red-500/10 px-3 py-1 text-xs text-red-300">
                      Revoked
                    </span>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>

        <footer className="flex justify-end border-t border-white/10 px-6 py-4">
          <button
            type="button"
            onClick={onClose}
            disabled={Boolean(busyAction)}
            className="rounded-lg border border-white/10 px-5 py-2 text-sm text-gray-300 transition hover:bg-white/10 disabled:opacity-50"
          >
            Close
          </button>
        </footer>
      </section>
    </div>
  );
}
