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

    # Step 1: Personal document ownership.
    is_owner = and_(
        Document.ownership_type == "user",
        Document.owner_user_id == user_id,
    )

    # Step 2: Current membership in an active organization.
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

    # Step 3: Organization-wide read access.
    organization_access = and_(
        Document.ownership_type == "organization",
        Document.access_scope == "organization",
        membership_exists,
        permission_levels[required_permission] <= permission_levels["read"],
    )

    # Step 4: Organization owner/admin access.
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
        ),
    )

    # Step 5: Explicit document permission.
    allowed_permissions = [
        permission
        for permission, level in permission_levels.items()
        if level >= permission_levels[required_permission]
    ]

    explicit_permission_exists = exists(
        select(1)
        .select_from(DocumentPermission)
        .where(
            DocumentPermission.user_id == user_id,
            DocumentPermission.document_id == Document.id,
            DocumentPermission.permission.in_(allowed_permissions),
            DocumentPermission.revoked_at.is_(None),
        )
    )

    # Explicit permissions on organization-owned documents
    # require current membership in an active organization.
    explicit_permission = and_(
        explicit_permission_exists,
        or_(
            Document.ownership_type == "user",
            and_(
                Document.ownership_type == "organization",
                membership_exists,
            ),
        ),
    )

    # Step 6: Combine access conditions.
    return or_(
        is_owner,
        organization_access,
        organization_admin,
        explicit_permission,
    )