
from sqlalchemy import (
    String,
    Integer,
    Text,
    DateTime,
    Index,
    func,
    CheckConstraint
)
from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class DocumentStorageCleanup(Base):

    __tablename__ = "document_storage_cleanups"

    __table_args__ = (
        Index(
            "ix_storage_cleanup_status_retry",
            "status",
            "next_retry_at"
        ),
        CheckConstraint(
            "attempts >= 0",
            name="ck_storage_cleanup_attempts_nonnegative"
        ),
        CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'failed')",
            name="ck_storage_cleanup_status"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    storage_path: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        unique=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending"
    )

    attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0"
    )

    last_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
