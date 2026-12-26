
import { useEffect, useState } from "react";
import { useOutletContext, useParams } from "react-router-dom";

import {
  getOrganizationMembers,
  type OrganizationMember,
  type OrganizationListItem,
} from "../../services/organizationService";

import {
  getOrganizationDocuments,
  type OrganizationDocumentItem,
} from "../../services/organizationDocuments";

interface OrganizationOutletContext {
  organization: OrganizationListItem;
}

export default function OrganizationOverviewPage() {
  const { organization } =
    useOutletContext<OrganizationOutletContext>();

  const { organizationId } = useParams<{ organizationId: string }>();
  const id = Number(organizationId);

  const [memberCount, setMemberCount] = useState<number | null>(null);
  const [documentCount, setDocumentCount] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    async function loadSummary() {
      try {
        setLoading(true);

        const [members, documents] = await Promise.all([
          getOrganizationMembers(id),
          getOrganizationDocuments(id),
        ]);

        if (!active) return;

        setMemberCount(members.length);
        setDocumentCount(documents.total_documents);
      } catch {
        if (!active) return;

        setMemberCount(null);
        setDocumentCount(null);
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadSummary();

    return () => {
      active = false;
    };
  }, [id]);

  const summaryCards = [
    {
      label: "Total members",
      value: memberCount,
      description: "People in this organization",
    },
    {
      label: "Organization documents",
      value: documentCount,
      description: "Shared documents",
    },
    {
      label: "Your role",
      value: organization.role,
      description: "Your organization access level",
    },
  ];

  return (
    <div className="space-y-7">
      <div>
        <h2 className="text-2xl font-bold text-white">
          Organization overview
        </h2>

        <p className="mt-2 text-sm text-slate-400">
          Welcome to {organization.name}. Here's an overview of your
          organization.
        </p>
      </div>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {summaryCards.map((card) => (
          <div
            key={card.label}
            className="rounded-xl border border-slate-800 bg-slate-900/70 p-6"
          >
            <p className="text-sm text-slate-400">{card.label}</p>

            <p className="mt-4 text-3xl font-bold capitalize text-white">
              {loading
                ? "..."
                : card.value === null
                  ? "—"
                  : card.value}
            </p>

            <p className="mt-2 text-xs text-slate-500">
              {card.description}
            </p>
          </div>
        ))}
      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6">
        <h3 className="text-lg font-semibold text-white">
          Workspace modules
        </h3>

        <p className="mt-2 text-sm text-slate-400">
          Use the organization menu to access the different management
          modules.
        </p>
      </section>
    </div>
  );
}
