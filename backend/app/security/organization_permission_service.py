
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import (
    Organization,
    OrganizationMembership
)


def get_organization_role(
    db: Session,
    user_id: int,
    organization_id: int
) -> str | None:

    statement = (
        select(OrganizationMembership.role)
        .join(
            Organization,
            Organization.id == OrganizationMembership.organization_id
        )
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.organization_id == organization_id,
            Organization.is_active.is_(True)
        )
    )

    return db.scalar(statement)


def can_manage_organization_members(
    db: Session,
    user_id: int,
    organization_id: int
) -> bool:

    role = get_organization_role(
        db=db,
        user_id=user_id,
        organization_id=organization_id
    )

    return role in {"owner", "admin"}
