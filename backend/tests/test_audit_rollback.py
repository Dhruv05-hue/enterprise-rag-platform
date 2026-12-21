
from sqlalchemy.exc import SQLAlchemyError

from app.database.session import SessionLocal
from app.database.models import OrganizationMembership
from app.ingestion.organization_membership_service import (
    update_organization_member_role
)
from app.security.audit_service import log_audit_event


ORGANIZATION_ID = 2
OWNER_USER_ID = 2
TARGET_USER_ID = 1


db = SessionLocal()

try:
    # Step 1: Verify the starting role
    membership = db.scalar(
        __import__("sqlalchemy").select(OrganizationMembership).where(
            OrganizationMembership.organization_id == ORGANIZATION_ID,
            OrganizationMembership.user_id == TARGET_USER_ID
        )
    )

    if membership is None:
        raise RuntimeError("Test membership not found.")

    if membership.role != "admin":
        raise RuntimeError(
            f"Expected admin role, found: {membership.role}"
        )

    print("Initial role:", membership.role)

    # Step 2: Update membership inside the transaction
    update_organization_member_role(
        db=db,
        organization_id=ORGANIZATION_ID,
        user_id=TARGET_USER_ID,
        new_role="member",
        actor_user_id=OWNER_USER_ID
    )

    print("Membership update flushed.")

    # Step 3: Deliberately make audit insertion fail.
    # The action column supports a maximum of 100 characters.
    log_audit_event(
        db=db,
        action="x" * 101,
        user_id=OWNER_USER_ID,
        organization_id=ORGANIZATION_ID,
        resource_type="organization_membership",
        resource_id=str(TARGET_USER_ID)
    )

    # This should never execute.
    db.commit()

except SQLAlchemyError as error:
    print("\nExpected database failure occurred.")
    print("Error type:", type(error).__name__)

    # Roll back the membership update too.
    db.rollback()

finally:
    db.close()


# Step 4: Verify using a fresh database session.
verify_db = SessionLocal()

try:
    membership = verify_db.scalar(
        __import__("sqlalchemy").select(OrganizationMembership).where(
            OrganizationMembership.organization_id == ORGANIZATION_ID,
            OrganizationMembership.user_id == TARGET_USER_ID
        )
    )

    print("\nFinal role after rollback:", membership.role)

    if membership.role == "admin":
        print("SUCCESS: Membership update was rolled back.")
    else:
        print("FAILURE: Membership role unexpectedly changed.")

finally:
    verify_db.close()
