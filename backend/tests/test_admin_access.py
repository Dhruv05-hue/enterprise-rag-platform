
from app.database.session import SessionLocal
from app.database.models import OrganizationMembership
from app.security.permission_service import check_document_permission

db = SessionLocal()

try:
    with db.begin_nested():

        membership = OrganizationMembership(
            user_id=1,
            organization_id=1,
            role="admin",
        )

        db.add(membership)
        db.flush()

        print("\nADMIN + RESTRICTED DOCUMENT")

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
