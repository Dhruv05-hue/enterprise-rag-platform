
import pytest
from sqlalchemy import select

from app.database.models import (
    User,
    Organization,
    OrganizationMembership,
    Document,
    DocumentPermission,
)

from app.ingestion.organization_membership_service import (
    remove_organization_member,
)

from app.security.permission_service import (
    check_document_permission,
)


# ============================================================
# TEST DATA HELPERS
# ============================================================

def create_test_setup(db):
    """Create an organization, owner, and member."""

    owner = User(
        email="acl_owner@example.com",
        hashed_password="test_hash",
        is_active=True,
    )

    member = User(
        email="acl_member@example.com",
        hashed_password="test_hash",
        is_active=True,
    )

    db.add_all([owner, member])
    db.flush()

    organization = Organization(
        name="ACL Test Organization",
        slug="acl-test-organization",
        is_active=True,
    )

    db.add(organization)
    db.flush()

    owner_membership = OrganizationMembership(
        user_id=owner.id,
        organization_id=organization.id,
        role="owner",
    )

    member_membership = OrganizationMembership(
        user_id=member.id,
        organization_id=organization.id,
        role="member",
    )

    db.add_all([
        owner_membership,
        member_membership,
    ])

    db.flush()

    return owner, member, organization


def create_document(
    db,
    *,
    filename,
    sha256,
    ownership_type,
    access_scope,
    owner_user_id=None,
    organization_id=None,
    uploaded_by_user_id=None,
):
    """Create a test document."""

    document = Document(
        filename=filename,
        sha256=sha256,
        file_size=100,
        ownership_type=ownership_type,
        access_scope=access_scope,
        owner_user_id=owner_user_id,
        organization_id=organization_id,
        uploaded_by_user_id=uploaded_by_user_id,
    )

    db.add(document)
    db.flush()

    return document


def create_permission(
    db,
    *,
    user_id,
    document_id,
    permission,
    granted_by_user_id,
):
    """Create an explicit document permission."""

    record = DocumentPermission(
        user_id=user_id,
        document_id=document_id,
        permission=permission,
        granted_by_user_id=granted_by_user_id,
    )

    db.add(record)
    db.flush()

    return record


# ============================================================
# TEST 1: MEMBERSHIP REMOVAL REVOKES EXPLICIT PERMISSIONS
# ============================================================

@pytest.mark.parametrize(
    "permission",
    ["read", "write", "manage"],
)
def test_membership_removal_revokes_all_explicit_permissions(
    test_db_session,
    permission,
):
    db = test_db_session

    owner, member, organization = create_test_setup(db)

    document = create_document(
        db,
        filename=f"{permission}_document.pdf",
        sha256={
            "read": "a" * 64,
            "write": "b" * 64,
            "manage": "c" * 64,
        }[permission],
        ownership_type="organization",
        access_scope="restricted",
        organization_id=organization.id,
        uploaded_by_user_id=owner.id,
    )

    permission_record = create_permission(
        db,
        user_id=member.id,
        document_id=document.id,
        permission=permission,
        granted_by_user_id=owner.id,
    )

    # Explicit permission works before membership removal.
    assert check_document_permission(
        db,
        member.id,
        document.id,
        permission,
    ) is True

    remove_organization_member(
        db=db,
        organization_id=organization.id,
        user_id=member.id,
        actor_user_id=owner.id,
    )

    # Permission history must be preserved but revoked.
    db.refresh(permission_record)

    assert permission_record.revoked_at is not None

    # All permission levels must be denied after removal.
    for required_permission in ("read", "write", "manage"):
        assert check_document_permission(
            db,
            member.id,
            document.id,
            required_permission,
        ) is False

    # Membership must be deleted.
    remaining_membership = db.scalar(
        select(OrganizationMembership.id).where(
            OrganizationMembership.user_id == member.id,
            OrganizationMembership.organization_id == organization.id,
        )
    )

    assert remaining_membership is None


# ============================================================
# TEST 2: PERSONAL DOCUMENT PERMISSIONS REMAIN UNAFFECTED
# ============================================================

def test_membership_removal_preserves_personal_document_permission(
    test_db_session,
):
    db = test_db_session

    owner, member, organization = create_test_setup(db)

    personal_document = create_document(
        db,
        filename="personal_document.pdf",
        sha256="d" * 64,
        ownership_type="user",
        access_scope="restricted",
        owner_user_id=owner.id,
        uploaded_by_user_id=owner.id,
    )

    personal_permission = create_permission(
        db,
        user_id=member.id,
        document_id=personal_document.id,
        permission="read",
        granted_by_user_id=owner.id,
    )

    remove_organization_member(
        db=db,
        organization_id=organization.id,
        user_id=member.id,
        actor_user_id=owner.id,
    )

    db.refresh(personal_permission)

    # Organization removal must not revoke personal-document access.
    assert personal_permission.revoked_at is None

    assert check_document_permission(
        db,
        member.id,
        personal_document.id,
        "read",
    ) is True


# ============================================================
# TEST 3: STALE PERMISSION CANNOT BYPASS MEMBERSHIP
# ============================================================

def test_stale_explicit_permission_cannot_bypass_membership(
    test_db_session,
):
    db = test_db_session

    owner, member, organization = create_test_setup(db)

    document = create_document(
        db,
        filename="stale_permission_document.pdf",
        sha256="e" * 64,
        ownership_type="organization",
        access_scope="restricted",
        organization_id=organization.id,
        uploaded_by_user_id=owner.id,
    )

    permission_record = create_permission(
        db,
        user_id=member.id,
        document_id=document.id,
        permission="manage",
        granted_by_user_id=owner.id,
    )

    # Simulate a stale permission record by deleting membership
    # without revoking the explicit permission.
    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == member.id,
            OrganizationMembership.organization_id == organization.id,
        )
    )

    assert membership is not None

    db.delete(membership)
    db.flush()

    # Explicit permission record is still active.
    assert permission_record.revoked_at is None

    # Authorization query must independently deny access.
    for required_permission in ("read", "write", "manage"):
        assert check_document_permission(
            db,
            member.id,
            document.id,
            required_permission,
        ) is False


# ============================================================
# TEST 4: REJOINING DOES NOT RESTORE REVOKED PERMISSIONS
# ============================================================

def test_rejoining_does_not_restore_revoked_permission(
    test_db_session,
):
    db = test_db_session

    owner, member, organization = create_test_setup(db)

    document = create_document(
        db,
        filename="rejoin_document.pdf",
        sha256="f" * 64,
        ownership_type="organization",
        access_scope="restricted",
        organization_id=organization.id,
        uploaded_by_user_id=owner.id,
    )

    permission_record = create_permission(
        db,
        user_id=member.id,
        document_id=document.id,
        permission="read",
        granted_by_user_id=owner.id,
    )

    remove_organization_member(
        db=db,
        organization_id=organization.id,
        user_id=member.id,
        actor_user_id=owner.id,
    )

    # Rejoin the organization.
    new_membership = OrganizationMembership(
        user_id=member.id,
        organization_id=organization.id,
        role="member",
    )

    db.add(new_membership)
    db.flush()

    db.refresh(permission_record)

    # Previous permission remains revoked.
    assert permission_record.revoked_at is not None

    # Rejoining must not restore the old permission.
    assert check_document_permission(
        db,
        member.id,
        document.id,
        "read",
    ) is False


# ============================================================
# TEST 5: ROLLBACK RESTORES MEMBERSHIP AND PERMISSIONS
# ============================================================

def test_membership_removal_rollback_restores_membership_and_permissions(
    test_db_session,
):
    db = test_db_session

    owner, member, organization = create_test_setup(db)

    document = create_document(
        db,
        filename="rollback_document.pdf",
        sha256="1" * 64,
        ownership_type="organization",
        access_scope="restricted",
        organization_id=organization.id,
        uploaded_by_user_id=owner.id,
    )

    permission_record = create_permission(
        db,
        user_id=member.id,
        document_id=document.id,
        permission="read",
        granted_by_user_id=owner.id,
    )

    # Establish a savepoint to isolate the removal operation.
    savepoint = db.begin_nested()

    remove_organization_member(
        db=db,
        organization_id=organization.id,
        user_id=member.id,
        actor_user_id=owner.id,
    )

    # Roll back the removal operation.
    savepoint.rollback()

    # Membership must be restored.
    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == member.id,
            OrganizationMembership.organization_id == organization.id,
        )
    )

    db.refresh(permission_record)

    assert membership is not None

    # Permission must also be restored.
    assert permission_record.revoked_at is None

    assert check_document_permission(
        db,
        member.id,
        document.id,
        "read",
    ) is True
