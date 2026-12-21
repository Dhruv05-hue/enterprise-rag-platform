
from typing import Any
from ipaddress import ip_address as parse_ip_address

from sqlalchemy.orm import Session

from app.database.models import AuditLog


def log_audit_event(
    db: Session,
    action: str,
    user_id: int | None = None,
    organization_id: int | None = None,
    document_id: int | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:

    # Validate audit action
    if not isinstance(action, str) or not action.strip():
        raise ValueError("Audit action cannot be empty.")

    if len(action) > 100:
        raise ValueError(
            "Audit action cannot exceed 100 characters."
        )

    # Validate resource type
    if resource_type is not None:
        if not isinstance(resource_type, str):
            raise ValueError("Resource type must be a string.")

        if len(resource_type) > 50:
            raise ValueError(
                "Resource type cannot exceed 50 characters."
            )

    # Validate resource ID
    if resource_id is not None:
        if not isinstance(resource_id, str):
            raise ValueError("Resource ID must be a string.")

        if len(resource_id) > 100:
            raise ValueError(
                "Resource ID cannot exceed 100 characters."
            )

    # Validate audit details
    if details is not None and not isinstance(details, dict):
        raise ValueError("Audit details must be a dictionary.")

    # Validate IP address
    if ip_address is not None:
        try:
            parse_ip_address(ip_address)
        except ValueError as error:
            raise ValueError(
                "Invalid IP address."
            ) from error

    audit_log = AuditLog(
        user_id=user_id,
        organization_id=organization_id,
        document_id=document_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip_address,
    )

    db.add(audit_log)

    # Flush only. The calling service or API owns the transaction.
    db.flush()

    return audit_log
