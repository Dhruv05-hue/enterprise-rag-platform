
from datetime import datetime

from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session

from app.database.models import AuditLog


def get_organization_audit_logs(
    db: Session,
    organization_id: int,
    skip: int = 0,
    limit: int = 20,
    action: str | None = None,
    user_id: int | None = None,
    document_id: int | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
):
    if organization_id <= 0:
        raise ValueError("Invalid organization ID.")

    if skip < 0:
        raise ValueError("Skip cannot be negative.")

    if limit < 1 or limit > 100:
        raise ValueError("Limit must be between 1 and 100.")

    if start_date and end_date and start_date > end_date:
        raise ValueError("Start date cannot be after end date.")

    filters = [
        AuditLog.organization_id == organization_id
    ]

    if action:
        filters.append(AuditLog.action == action)

    if user_id is not None:
        filters.append(AuditLog.user_id == user_id)

    if document_id is not None:
        filters.append(AuditLog.document_id == document_id)

    if start_date:
        filters.append(AuditLog.created_at >= start_date)

    if end_date:
        filters.append(AuditLog.created_at <= end_date)

    count_stmt = (
        select(func.count(AuditLog.id))
        .where(*filters)
    )

    total = db.scalar(count_stmt) or 0

    logs_stmt = (
        select(AuditLog)
        .where(*filters)
        .order_by(desc(AuditLog.created_at), desc(AuditLog.id))
        .offset(skip)
        .limit(limit)
    )

    logs = db.scalars(logs_stmt).all()

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": logs
    }
