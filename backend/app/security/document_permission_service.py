
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import (
    Document,
    DocumentPermission,
    OrganizationMembership,
    User,
)
from app.security.authorization_query import (
    get_authorized_document_condition,
)


PERMISSION_LEVELS = {
    "read": 1,
    "write": 2,
    "manage": 3,
}


def _get_manage_authorization(
    db: Session,
    document_id: int,
    actor_user_id: int,
) -> Document:

    condition = get_authorized_document_condition(
        user_id=actor_user_id,
        required_permission="manage",
    )

    statement = (
        select(Document)
        .where(
            Document.id == document_id,
            condition,
        )
    )

    document = db.scalars(statement).first()

    if document is None:
        raise LookupError(
            "Document not found or access denied."
        )

    return document


def _validate_target_user(
    db: Session,
    document: Document,
    target_user_id: int,
    actor_user_id: int,
) -> User:

    if target_user_id == actor_user_id:
        raise ValueError(
            "You cannot grant document permissions to yourself."
        )

    user = db.get(User, target_user_id)

    if user is None or not user.is_active:
        raise LookupError("Active user not found.")

    # Organization-owned documents can only be shared
    # with members of the same organization.
    if document.ownership_type == "organization":

        membership = db.scalar(
            select(OrganizationMembership.id).where(
                OrganizationMembership.user_id == target_user_id,
                OrganizationMembership.organization_id
                == document.organization_id,
            )
        )

        if membership is None:
            raise ValueError(
                "Target user must belong to the document's organization."
            )

    return user


def grant_document_permission(
    db: Session,
    document_id: int,
    target_user_id: int,
    permission: str,
    actor_user_id: int,
) -> DocumentPermission:

    if permission not in PERMISSION_LEVELS:
        raise ValueError("Invalid permission level.")

    document = _get_manage_authorization(
        db=db,
        document_id=document_id,
        actor_user_id=actor_user_id,
    )

    _validate_target_user(
        db=db,
        document=document,
        target_user_id=target_user_id,
        actor_user_id=actor_user_id,
    )

    existing = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.user_id == target_user_id,
            DocumentPermission.revoked_at.is_(None),
        )
    )

    if existing is not None:
        raise ValueError(
            "An active permission already exists. Update it instead."
        )

    permission_record = DocumentPermission(
        document_id=document_id,
        user_id=target_user_id,
        permission=permission,
        granted_by_user_id=actor_user_id,
    )

    db.add(permission_record)

    # Flush generates the permission ID without committing.
    # The API route owns the complete transaction.
    db.flush()

    return permission_record


def list_document_permissions(
    db: Session,
    document_id: int,
    actor_user_id: int,
) -> list[dict]:

    _get_manage_authorization(
        db=db,
        document_id=document_id,
        actor_user_id=actor_user_id,
    )

    statement = (
        select(
            DocumentPermission,
            User.email,
        )
        .join(
            User,
            User.id == DocumentPermission.user_id,
        )
        .where(
            DocumentPermission.document_id == document_id,
        )
        .order_by(DocumentPermission.created_at.desc())
    )

    results = db.execute(statement).all()

    return [
        {
            "id": record.id,
            "user_id": record.user_id,
            "email": email,
            "permission": record.permission,
            "granted_by_user_id": record.granted_by_user_id,
            "revoked_at": record.revoked_at,
            "created_at": record.created_at,
            "is_active": record.revoked_at is None,
        }
        for record, email in results
    ]


def update_document_permission(
    db: Session,
    document_id: int,
    target_user_id: int,
    new_permission: str,
    actor_user_id: int,
) -> DocumentPermission:

    if new_permission not in PERMISSION_LEVELS:
        raise ValueError("Invalid permission level.")

    document = _get_manage_authorization(
        db=db,
        document_id=document_id,
        actor_user_id=actor_user_id,
    )

    _validate_target_user(
        db=db,
        document=document,
        target_user_id=target_user_id,
        actor_user_id=actor_user_id,
    )

    existing = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.user_id == target_user_id,
            DocumentPermission.revoked_at.is_(None),
        )
    )

    if existing is None:
        raise LookupError("Active permission not found.")

    # Preserve the old permission as revoked history.
    existing.revoked_at = datetime.now(timezone.utc)

    db.flush()

    # Create a new active permission record.
    updated_record = DocumentPermission(
        document_id=document_id,
        user_id=target_user_id,
        permission=new_permission,
        granted_by_user_id=actor_user_id,
    )

    db.add(updated_record)
    db.flush()

    # No commit here. The API route owns the transaction.
    return updated_record


def revoke_document_permission(
    db: Session,
    document_id: int,
    target_user_id: int,
    actor_user_id: int,
) -> DocumentPermission:

    # Step 1: Verify manage authorization
    _get_manage_authorization(
        db=db,
        document_id=document_id,
        actor_user_id=actor_user_id,
    )

    # Step 2: Find active permission
    existing = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.user_id == target_user_id,
            DocumentPermission.revoked_at.is_(None),
        )
    )

    if existing is None:
        raise LookupError("Active permission not found.")

    # Step 3: Revoke permission while preserving history
    existing.revoked_at = datetime.now(timezone.utc)

    db.flush()

    # No commit here. The API route owns the transaction.
    return existing
