
from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    Index,
    func,
)

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class AuditLog(Base):

    __tablename__ = "audit_logs"

    __table_args__ = (
        Index(
            "ix_audit_logs_user_id",
            "user_id",
        ),
        Index(
            "ix_audit_logs_organization_id",
            "organization_id",
        ),
        Index(
            "ix_audit_logs_document_id",
            "document_id",
        ),
        Index(
            "ix_audit_logs_action",
            "action",
        ),
        Index(
            "ix_audit_logs_created_at",
            "created_at",
        ),
    )

    # Unique audit event ID
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    # User who performed the action
    # Historical reference; intentionally no foreign key.
    user_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # Related organization
    # Historical reference; intentionally no foreign key.
    organization_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # Related document
    # Historical reference; intentionally no foreign key.
    document_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # Type of activity
    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # Type of affected resource
    resource_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    # ID of affected resource
    resource_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    # Additional event information
    details: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Client IP address
    ip_address: Mapped[str | None] = mapped_column(
        String(45),
        nullable=True,
    )

    # Event creation timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
