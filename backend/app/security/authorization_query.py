
from sqlalchemy import select, exists, and_, or_

from app.database.models import (
    Document,
    DocumentPermission,
    Organization,
    OrganizationMembership,
)


def get_authorized_document_condition(
    user_id: int,
    required_permission: str = "read",
):
    """
    Returns a SQLAlchemy condition that determines
    whether a user can access a document.
    """

    permission_levels = {
        "read": 1,
        "write": 2,
        "manage": 3,
    }

    if required_permission not in permission_levels:
        raise ValueError("Invalid permission level.")

    # Step 1: Document owner.
    is_owner = and_(
        Document.ownership_type == "user",
        Document.owner_user_id == user_id,
    )

    # Step 2: Active organization membership.
    membership_exists = exists(
        select(1)
        .select_from(OrganizationMembership)
        .join(
            Organization,
            Organization.id == OrganizationMembership.organization_id,
        )
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.organization_id == Document.organization_id,
            Organization.is_active.is_(True),
        )
    )

    # Step 3: Organization-wide access.
    organization_access = and_(
        Document.ownership_type == "organization",
        Document.access_scope == "organization",
        membership_exists,
        permission_levels[required_permission] <= permission_levels["read"],
    )

    organization_admin = and_(
        Document.ownership_type == "organization",
        exists(
            select(1)
            .select_from(OrganizationMembership)
            .join(
                Organization,
                Organization.id == OrganizationMembership.organization_id,
            )
            .where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.organization_id == Document.organization_id,
                Organization.is_active.is_(True),
                OrganizationMembership.role.in_(["owner", "admin"]),
            )
        )
    )

    # Step 5: Explicit permission.
    allowed_permissions = [
        permission
        for permission, level in permission_levels.items()
        if level >= permission_levels[required_permission]
    ]

    explicit_permission = exists(
        select(1)
        .select_from(DocumentPermission)
        .where(
            DocumentPermission.user_id == user_id,
            DocumentPermission.document_id == Document.id,
            DocumentPermission.permission.in_(allowed_permissions),
            DocumentPermission.revoked_at.is_(None),
        )
    )

    # Step 6: Combine all access conditions.
    return or_(
        is_owner,
        organization_access,
        organization_admin,
        explicit_permission,
    )
