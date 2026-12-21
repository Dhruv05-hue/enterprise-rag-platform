
from datetime import datetime

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    CheckConstraint,
    Index,
    func,
    text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class Document(Base):

    __tablename__ = "documents"

    __table_args__ = (
        CheckConstraint(
            """
            (ownership_type = 'user'
                AND owner_user_id IS NOT NULL
                AND organization_id IS NULL)
            OR
            (ownership_type = 'organization'
                AND organization_id IS NOT NULL
                AND owner_user_id IS NULL)
            """,
            name="ck_document_ownership"
        ),

        Index(
            "uq_user_document_sha256",
            "owner_user_id",
            "sha256",
            unique=True,
            postgresql_where=text("ownership_type = 'user'")
        ),

        Index(
            "uq_organization_document_sha256",
            "organization_id",
            "sha256",
            unique=True,
            postgresql_where=text("ownership_type = 'organization'")
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True
    )

    file_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(50),
        default="uploaded",
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    storage_path: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    ownership_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    owner_user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
        index=True
    )

    organization_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=True,
        index=True
    )

    uploaded_by_user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    access_scope: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )
