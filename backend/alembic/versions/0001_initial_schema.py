
"""Create the original Enterprise RAG database schema.

Revision ID: 0001_initial_schema
Revises:
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels = None
depends_on = None


def upgrade() -> None:

    # Ensure pgvector is available before creating embedding columns.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # --------------------------------------------------
    # 1. Users
    # --------------------------------------------------

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
    )

    op.create_index("ix_users_id", "users", ["id"])
    op.create_index(
        "ix_users_email",
        "users",
        ["email"],
        unique=True,
    )

    # --------------------------------------------------
    # 2. Documents — original pre-ACL schema
    # --------------------------------------------------

    op.create_table(
        "documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("storage_path", sa.String(500), nullable=True),
    )

    op.create_index("ix_documents_id", "documents", ["id"])
    op.create_index(
        "ix_documents_sha256",
        "documents",
        ["sha256"],
        unique=True,
    )

    # --------------------------------------------------
    # 3. Document pages
    # --------------------------------------------------

    op.create_table(
        "document_pages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("extraction_method", sa.String(50), nullable=False),
        sa.Column("quality", sa.String(50), nullable=False),
        sa.Column("needs_ocr", sa.Boolean(), nullable=False),
        sa.Column("character_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "document_id",
            "page_number",
            name="uq_document_page",
        ),
    )

    op.create_index("ix_document_pages_id", "document_pages", ["id"])
    op.create_index(
        "ix_document_pages_document_id",
        "document_pages",
        ["document_id"],
    )

    # --------------------------------------------------
    # 4. Document chunks
    # --------------------------------------------------

    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_page_id", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("character_count", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("embedding", Vector(384), nullable=True),
        sa.ForeignKeyConstraint(
            ["document_page_id"],
            ["document_pages.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "document_page_id",
            "chunk_index",
            name="uq_document_chunk",
        ),
    )

    op.create_index("ix_document_chunks_id", "document_chunks", ["id"])
    op.create_index(
        "ix_document_chunks_document_page_id",
        "document_chunks",
        ["document_page_id"],
    )

    # --------------------------------------------------
    # 5. Document permissions — original pre-ACL schema
    # --------------------------------------------------

    op.create_table(
        "document_permissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("permission", sa.String(20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "user_id",
            "document_id",
            name="uq_user_document_permission",
        ),
    )

    op.create_index(
        "ix_document_permissions_id",
        "document_permissions",
        ["id"],
    )
    op.create_index(
        "ix_document_permissions_user_id",
        "document_permissions",
        ["user_id"],
    )
    op.create_index(
        "ix_document_permissions_document_id",
        "document_permissions",
        ["document_id"],
    )


def downgrade() -> None:

    # Reverse dependency order.

    op.drop_index(
        "ix_document_permissions_document_id",
        table_name="document_permissions",
    )
    op.drop_index(
        "ix_document_permissions_user_id",
        table_name="document_permissions",
    )
    op.drop_index(
        "ix_document_permissions_id",
        table_name="document_permissions",
    )
    op.drop_table("document_permissions")

    op.drop_index(
        "ix_document_chunks_document_page_id",
        table_name="document_chunks",
    )
    op.drop_index(
        "ix_document_chunks_id",
        table_name="document_chunks",
    )
    op.drop_table("document_chunks")

    op.drop_index(
        "ix_document_pages_document_id",
        table_name="document_pages",
    )
    op.drop_index(
        "ix_document_pages_id",
        table_name="document_pages",
    )
    op.drop_table("document_pages")

    op.drop_index(
        "ix_documents_sha256",
        table_name="documents",
    )
    op.drop_index(
        "ix_documents_id",
        table_name="documents",
    )
    op.drop_table("documents")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")
