
from app.database.session import SessionLocal
from app.database.models import (
    Document,
    OrganizationMembership,
)
from app.security.permission_service import check_document_permission


db = SessionLocal()

try:
    with db.begin_nested():

        document = db.get(Document, 2)

        # Test 1: Regular member + restricted document.
        membership = OrganizationMembership(
            user_id=1,
            organization_id=1,
            role="member",
        )

        db.add(membership)
        db.flush()

        print("\nTEST 1: Member + restricted document")
        print("READ:", check_document_permission(db, 1, 2, "read"))
        print("WRITE:", check_document_permission(db, 1, 2, "write"))

        # Test 2: Organization-wide document.
        document.access_scope = "organization"
        db.flush()

        print("\nTEST 2: Member + organization-wide document")
        print("READ:", check_document_permission(db, 1, 2, "read"))
        print("WRITE:", check_document_permission(db, 1, 2, "write"))

        # Test 3: Admin + restricted document.
        membership.role = "admin"
        document.access_scope = "restricted"
        db.flush()

        print("\nTEST 3: Admin + restricted document")
        print("READ:", check_document_permission(db, 1, 2, "read"))
        print("WRITE:", check_document_permission(db, 1, 2, "write"))
        print("MANAGE:", check_document_permission(db, 1, 2, "manage"))

finally:
    db.rollback()
    db.close()

print("\nTemporary organization tests completed.")
print("All changes rolled back.")
