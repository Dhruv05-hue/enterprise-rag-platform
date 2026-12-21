
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Document
from app.security.authorization_query import (
    get_authorized_document_condition,
)


def check_document_permission(
    db: Session,
    user_id: int,
    document_id: int,
    required_permission: str = "read",
) -> bool:

    # Step 1: Validate IDs
    if user_id <= 0:
        raise ValueError("Invalid user ID.")

    if document_id <= 0:
        raise ValueError("Invalid document ID.")

    # Step 2: Get the centralized authorization condition
    authorized_condition = get_authorized_document_condition(
        user_id=user_id,
        required_permission=required_permission,
    )

    # Step 3: Check document existence and authorization together
    statement = (
        select(Document.id)
        .where(
            Document.id == document_id,
            authorized_condition,
        )
    )

    # Step 4: Return True only if an authorized document exists
    return db.scalar(statement) is not None
