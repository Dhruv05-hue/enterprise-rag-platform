
from sqlalchemy import select, delete

from app.database.session import SessionLocal
from app.database.models import DocumentPermission
from app.security.document_permission_service import (
    grant_document_permission,
    update_document_permission,
    revoke_document_permission,
)


# Dedicated test data
owner_id = 2
recipient_id = 1
document_id = 12

db = SessionLocal()

try:
    print("Owner:", owner_id)
    print("Recipient:", recipient_id)
    print("Document:", document_id)

    # Test 1: Grant read permission
    grant = grant_document_permission(
        db=db,
        document_id=document_id,
        target_user_id=recipient_id,
        permission="read",
        actor_user_id=owner_id,
    )

    print("Grant read:", grant.permission)

    # Test 2: Verify active permission
    active_permission = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.user_id == recipient_id,
            DocumentPermission.revoked_at.is_(None),
        )
    )

    assert active_permission is not None
    print("Active permission:", active_permission.permission)

    # Test 3: Upgrade read to write
    updated = update_document_permission(
        db=db,
        document_id=document_id,
        target_user_id=recipient_id,
        new_permission="write",
        actor_user_id=owner_id,
    )

    print("Updated permission:", updated.permission)

    # Test 4: Verify historical read permission
    historical_read = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.user_id == recipient_id,
            DocumentPermission.permission == "read",
        )
    )

    assert historical_read is not None
    assert historical_read.revoked_at is not None

    print(
        "Old read permission revoked:",
        historical_read.revoked_at is not None,
    )

    # Test 5: Revoke write permission
    revoke_document_permission(
        db=db,
        document_id=document_id,
        target_user_id=recipient_id,
        actor_user_id=owner_id,
    )

    active_after_revoke = db.scalar(
        select(DocumentPermission).where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.user_id == recipient_id,
            DocumentPermission.revoked_at.is_(None),
        )
    )

    assert active_after_revoke is None

    print("Active permission after revoke:", active_after_revoke)

    print("\nAll permission service tests passed.")

finally:
    # Remove permission history created for this dedicated test document.
    db.execute(
        delete(DocumentPermission).where(
            DocumentPermission.document_id == document_id,
            DocumentPermission.user_id == recipient_id,
        )
    )
    db.commit()
    db.close()

print("Permission service test completed.")
