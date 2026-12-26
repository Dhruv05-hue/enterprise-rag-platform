
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Organization, OrganizationMembership


def generate_organization_slug(name: str) -> str:
    slug = name.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")

    if not slug:
        raise ValueError("Organization name cannot produce a valid slug.")

    return slug


def create_organization(
    db: Session,
    name: str,
    creator_user_id: int
) -> Organization:

    name = name.strip()

    if not name:
        raise ValueError("Organization name cannot be empty.")

    if creator_user_id <= 0:
        raise ValueError("Invalid creator user ID.")

    base_slug = generate_organization_slug(name)
    slug = base_slug
    counter = 1

    # Generate a unique slug
    while db.scalar(
        select(Organization.id).where(
            Organization.slug == slug
        )
    ) is not None:
        counter += 1
        slug = f"{base_slug}-{counter}"

    # Create organization
    organization = Organization(
        name=name,
        slug=slug,
        is_active=True
    )

    db.add(organization)

    # Generate organization ID without committing
    db.flush()

    # Automatically assign creator as owner
    membership = OrganizationMembership(
        user_id=creator_user_id,
        organization_id=organization.id,
        role="owner"
    )

    db.add(membership)

    # Flush membership without committing
    db.flush()

    return organization


def list_user_organizations(
    db: Session,
    user_id: int
) -> list[dict]:

    if user_id <= 0:
        raise ValueError("Invalid user ID.")

    results = db.execute(
        select(
            Organization.id,
            Organization.name,
            Organization.slug,
            Organization.is_active,
            OrganizationMembership.role,
        )
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .where(
            OrganizationMembership.user_id == user_id,
            Organization.is_active.is_(True),
        )
        .order_by(Organization.name.asc())
    ).all()

    return [
        {
            "id": row.id,
            "name": row.name,
            "slug": row.slug,
            "is_active": row.is_active,
            "role": row.role,
        }
        for row in results
    ]


def get_organization_settings(
    db: Session,
    organization_id: int,
    user_id: int,
) -> dict:

    if organization_id <= 0 or user_id <= 0:
        raise ValueError("Invalid organization or user ID.")

    result = db.execute(
        select(
            Organization.id,
            Organization.name,
            Organization.slug,
            Organization.is_active,
            Organization.created_at,
            OrganizationMembership.role,
        )
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .where(
            Organization.id == organization_id,
            OrganizationMembership.user_id == user_id,
            Organization.is_active.is_(True),
        )
    ).first()

    if result is None:
        raise LookupError("Organization not found or access denied.")

    return {
        "id": result.id,
        "name": result.name,
        "slug": result.slug,
        "is_active": result.is_active,
        "created_at": result.created_at,
        "role": result.role,
    }


def update_organization_name(
    db: Session,
    organization_id: int,
    name: str,
) -> Organization:

    if organization_id <= 0:
        raise ValueError("Invalid organization ID.")

    name = name.strip()

    if len(name) < 2:
        raise ValueError("Organization name must contain at least 2 characters.")

    if len(name) > 255:
        raise ValueError("Organization name cannot exceed 255 characters.")

    organization = db.scalar(
        select(Organization)
        .where(
            Organization.id == organization_id,
            Organization.is_active.is_(True),
        )
        .with_for_update()
    )

    if organization is None:
        raise LookupError("Organization not found or inactive.")

    organization.name = name

    db.flush()

    return organization


def deactivate_organization(
    db: Session,
    organization_id: int,
) -> Organization:

    if organization_id <= 0:
        raise ValueError("Invalid organization ID.")

    organization = db.scalar(
        select(Organization)
        .where(
            Organization.id == organization_id,
            Organization.is_active.is_(True),
        )
        .with_for_update()
    )

    if organization is None:
        raise LookupError("Organization not found or already inactive.")

    organization.is_active = False

    db.flush()

    return organization
