
from app.database.session import SessionLocal
from app.database.models import (
    Document,
    OrganizationMembership,
)
from app.security.permission_service import check_document_permission

db = SessionLocal()

try:
    with db.begin_nested():

        # Temporarily make user 1 a member of organization 1.
        membership = OrganizationMembership(
            user_id=1,
            organization_id=1,
            role="member",
        )

        db.add(membership)
        db.flush()

        document = db.get(Document, 2)

        # Test 1: Restricted document.
        print("\nMEMBER + RESTRICTED DOCUMENT")
        print(
            "READ:",
            check_document_permission(db, 1, 2, "read")
        )

        # Temporarily change document scope.
        document.access_scope = "organization"
        db.flush()

        # Test 2: Organization-wide document.
        print("\nMEMBER + ORGANIZATION DOCUMENT")
        print(
            "READ:",
            check_document_permission(db, 1, 2, "read")
        )
        print(
            "WRITE:",
            check_document_permission(db, 1, 2, "write")
        )
        print(
            "MANAGE:",
            check_document_permission(db, 1, 2, "manage")
        )

finally:
    db.rollback()
    db.close()

print("\nTemporary changes rolled back.")
