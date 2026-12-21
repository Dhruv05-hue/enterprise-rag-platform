
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import (
    User,
    Document,
    DocumentPermission
)

from app.security.permission_service import check_document_permission


ALLOWED_PERMISSIONS = {"read", "write", "manage"}


def grant_document_permission(
    db: Session,
    document_id: int,
    target_user_id: int,
    granted_by_user_id: int,
    permission: str
) -> DocumentPermission:

    # Step 1: Validate permission level
    if permission not in ALLOWED_PERMISSIONS:
        raise ValueError("Invalid permission level.")

    # Step 2: Prevent self-sharing
    if target_user_id == granted_by_user_id:
        raise ValueError("Cannot grant permission to yourself.")

    # Step 3: Verify document exists
    document = db.get(Document, document_id)

    if document is None:
        raise LookupError("Document not found.")

    # Step 4: Verify granting user has manage permission
    can_manage = check_document_permission(
        db=db,
        user_id=granted_by_user_id,
        document_id=document_id,
        required_permission="manage"
    )

    if not can_manage:
        raise PermissionError("Manage permission required.")

    # Step 5: Verify target user exists and is active
    target_user = db.get(User, target_user_id)

    if target_user is None or not target_user.is_active:
        raise LookupError("Active target user not found.")

    # Step 6: Check for an existing active permission
    existing_permission = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.user_id == target_user_id,
            DocumentPermission.revoked_at.is_(None)
        )
    )

    if existing_permission:
        raise ValueError("Active permission already exists.")

    # Step 7: Create permission record
    permission_record = DocumentPermission(
        document_id=document_id,
        user_id=target_user_id,
        permission=permission,
        granted_by_user_id=granted_by_user_id,
        revoked_at=None
    )

    try:
        db.add(permission_record)
        db.commit()
        db.refresh(permission_record)

        return permission_record

    except Exception:
        db.rollback()
        raise


def list_document_permissions(
    db: Session,
    document_id: int,
    requesting_user_id: int
) -> list[dict]:

    # Verify manage permission
    can_manage = check_document_permission(
        db=db,
        user_id=requesting_user_id,
        document_id=document_id,
        required_permission="manage"
    )

    if not can_manage:
        raise PermissionError("Manage permission required.")

    statement = (
        select(
            DocumentPermission.id,
            DocumentPermission.user_id,
            User.email,
            DocumentPermission.permission,
            DocumentPermission.granted_by_user_id,
            DocumentPermission.created_at
        )
        .join(
            User,
            User.id == DocumentPermission.user_id
        )
        .where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.revoked_at.is_(None)
        )
        .order_by(DocumentPermission.created_at.desc())
    )

    return [
        {
            "id": row.id,
            "user_id": row.user_id,
            "email": row.email,
            "permission": row.permission,
            "granted_by_user_id": row.granted_by_user_id,
            "created_at": row.created_at
        }
        for row in db.execute(statement)
    ]



def update_document_permission(
    db: Session,
    document_id: int,
    target_user_id: int,
    requesting_user_id: int,
    new_permission: str
) -> DocumentPermission:

    if new_permission not in ALLOWED_PERMISSIONS:
        raise ValueError("Invalid permission level.")

    can_manage = check_document_permission(
        db=db,
        user_id=requesting_user_id,
        document_id=document_id,
        required_permission="manage"
    )

    if not can_manage:
        raise PermissionError("Manage permission required.")

    permission_record = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.user_id == target_user_id,
            DocumentPermission.revoked_at.is_(None)
        )
    )

    if permission_record is None:
        raise LookupError("Active document permission not found.")

    try:
        permission_record.permission = new_permission

        db.commit()
        db.refresh(permission_record)

        return permission_record

    except Exception:
        db.rollback()
        raise



def revoke_document_permission(
    db: Session,
    document_id: int,
    target_user_id: int,
    requesting_user_id: int
) -> DocumentPermission:

    # Step 1: Verify manage permission
    can_manage = check_document_permission(
        db=db,
        user_id=requesting_user_id,
        document_id=document_id,
        required_permission="manage"
    )

    if not can_manage:
        raise PermissionError("Manage permission required.")

    # Step 2: Find active permission
    permission_record = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.user_id == target_user_id,
            DocumentPermission.revoked_at.is_(None)
        )
    )

    if permission_record is None:
        raise LookupError("Active document permission not found.")

    # Step 3: Revoke without deleting the record
    try:
        permission_record.revoked_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(permission_record)

        return permission_record

    except Exception:
        db.rollback()
        raise



