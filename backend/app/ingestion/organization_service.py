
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
