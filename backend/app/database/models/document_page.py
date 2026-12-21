
from sqlalchemy import (
    String,
    Integer,
    Text,
    Boolean,
    ForeignKey
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import UniqueConstraint

from app.database.session import Base


class DocumentPage(Base):

    __tablename__ = "document_pages"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    document_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    page_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    original_text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    extraction_method: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    quality: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    needs_ocr: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False
    )

    character_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    __table_args__ = (
    UniqueConstraint(
        "document_id",
        "page_number",
        name="uq_document_page"
    ),
)
