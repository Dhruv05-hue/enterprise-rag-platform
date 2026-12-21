
from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    Index,
    CheckConstraint,
    text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class DocumentPermission(Base):

    __tablename__ = "document_permissions"

    __table_args__ = (
        CheckConstraint(
            "permission IN ('read', 'write', 'manage')",
            name="ck_document_permission_level"
        ),

        Index(
            "uq_active_user_document_permission",
            "user_id",
            "document_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL")
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    document_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    permission: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    granted_by_user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
