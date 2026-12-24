
from sqlalchemy import select
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.database.models import (
    User,
    Organization,
    OrganizationMembership,
    Document,
    DocumentPermission,
)


ALLOWED_ROLES = {"owner", "admin", "member"}


def get_membership(
    db: Session,
    organization_id: int,
    user_id: int
) -> OrganizationMembership | None:

    return db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id
        )
    )


def validate_member_management(
    db: Session,
    organization_id: int,
    actor_user_id: int,
    target_user_id: int,
    action: str
) -> tuple[OrganizationMembership, OrganizationMembership]:

    actor = get_membership(
        db, organization_id, actor_user_id
    )

    target = get_membership(
        db, organization_id, target_user_id
    )

    if actor is None:
        raise PermissionError("You are not an organization member.")

    if target is None:
        raise LookupError("Membership not found.")

    if actor_user_id == target_user_id:
        raise PermissionError("You cannot modify your own membership.")

    if target.role == "owner":
        raise PermissionError("The organization owner is protected.")

    if actor.role == "owner":
        return actor, target

    if actor.role == "admin":
        if target.role != "member":
            raise PermissionError(
                "Admins can only manage ordinary members."
            )

        if action == "update" and target.role == "member":
            raise PermissionError(
                "Only the owner can change member roles."
            )

        return actor, target

    raise PermissionError("Insufficient organization permissions.")



def add_organization_member(
    db: Session,
    organization_id: int,
    email: str,
    actor_user_id: int,
    role: str = "member"
) -> OrganizationMembership:

    if role not in {"admin", "member"}:
        raise ValueError("Invalid membership role.")

    actor = get_membership(
        db, organization_id, actor_user_id
    )

    if actor is None or actor.role not in {"owner", "admin"}:
        raise PermissionError("Insufficient permissions.")

    if actor.role == "admin" and role != "member":
        raise PermissionError("Admins can only add members.")

    organization = db.get(Organization, organization_id)

    if organization is None or not organization.is_active:
        raise LookupError("Organization not found.")

    user = db.scalar(
        select(User).where(
            User.email == email.strip().lower(),
            User.is_active.is_(True)
        )
    )

    if user is None:
        raise LookupError("Active user not found.")

    if get_membership(db, organization_id, user.id):
        raise ValueError("User is already a member.")

    membership = OrganizationMembership(
        user_id=user.id,
        organization_id=organization_id,
        role=role
    )

    db.add(membership)
    db.flush()

    return membership



def list_organization_members(
    db: Session,
    organization_id: int
) -> list[dict]:

    statement = (
        select(
            User.id,
            User.email,
            OrganizationMembership.role
        )
        .join(
            OrganizationMembership,
            OrganizationMembership.user_id == User.id
        )
        .where(
            OrganizationMembership.organization_id == organization_id
        )
        .order_by(User.id)
    )

    return [
        {
            "user_id": row.id,
            "email": row.email,
            "role": row.role
        }
        for row in db.execute(statement)
    ]



def update_organization_member_role(
    db: Session,
    organization_id: int,
    user_id: int,
    new_role: str,
    actor_user_id: int
) -> OrganizationMembership:

    if new_role not in {"admin", "member"}:
        raise ValueError("Invalid membership role.")

    _, membership = validate_member_management(
        db=db,
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        target_user_id=user_id,
        action="update"
    )

    membership.role = new_role

    db.flush()

    return membership



def remove_organization_member(
    db: Session,
    organization_id: int,
    user_id: int,
    actor_user_id: int
) -> None:

    _, membership = validate_member_management(
        db=db,
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        target_user_id=user_id,
        action="delete"
    )

    # Find all active explicit permissions granted to this
    # member on documents owned by this organization.
    active_permissions = db.scalars(
        select(DocumentPermission)
        .join(
            Document,
            Document.id == DocumentPermission.document_id,
        )
        .where(
            DocumentPermission.user_id == user_id,
            DocumentPermission.revoked_at.is_(None),
            Document.ownership_type == "organization",
            Document.organization_id == organization_id,
        )
    ).all()

    revoked_at = datetime.now(timezone.utc)

    # Preserve permission history.
    for permission in active_permissions:
        permission.revoked_at = revoked_at

    # Remove membership after revoking explicit permissions.
    db.delete(membership)

    # Do not commit here. The API route owns the transaction.
    db.flush()
