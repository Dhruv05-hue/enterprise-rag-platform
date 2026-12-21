
from datetime import datetime, timezone

from app.database.session import SessionLocal
from app.database.models import DocumentPermission
from app.security.permission_service import check_document_permission


db = SessionLocal()

try:
    # Start a temporary transaction.
    with db.begin_nested():

        # Test 1: WRITE permission.
        write_permission = DocumentPermission(
            user_id=1,
            document_id=2,
            permission="write",
            granted_by_user_id=1,
        )

        db.add(write_permission)
        db.flush()

        print("\nWRITE permission tests:")
        print("READ:", check_document_permission(db, 1, 2, "read"))
        print("WRITE:", check_document_permission(db, 1, 2, "write"))
        print("MANAGE:", check_document_permission(db, 1, 2, "manage"))

        # Test 2: Revoke WRITE permission.
        write_permission.revoked_at = datetime.now(timezone.utc)
        db.flush()

        print("\nAfter revoking WRITE:")
        print("READ:", check_document_permission(db, 1, 2, "read"))
        print("WRITE:", check_document_permission(db, 1, 2, "write"))

        # Test 3: MANAGE permission.
        manage_permission = DocumentPermission(
            user_id=1,
            document_id=2,
            permission="manage",
            granted_by_user_id=1,
        )

        db.add(manage_permission)
        db.flush()

        print("\nMANAGE permission tests:")
        print("READ:", check_document_permission(db, 1, 2, "read"))
        print("WRITE:", check_document_permission(db, 1, 2, "write"))
        print("MANAGE:", check_document_permission(db, 1, 2, "manage"))

        # The savepoint will roll back all temporary records.


finally:
    db.rollback()
    db.close()

print("\nTemporary test completed. Database changes rolled back.")
