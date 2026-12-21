
"""remove audit log foreign keys

Revision ID: cb8cea6680c2
Revises: 1c1ee7c5f386
Create Date: 2026-12-21 22:23:36.181780
"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "cb8cea6680c2"
down_revision: Union[str, Sequence[str], None] = "1c1ee7c5f386"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Remove foreign keys from immutable audit logs."""

    op.drop_constraint(
        "audit_logs_user_id_fkey",
        "audit_logs",
        type_="foreignkey",
    )

    op.drop_constraint(
        "audit_logs_organization_id_fkey",
        "audit_logs",
        type_="foreignkey",
    )

    op.drop_constraint(
        "audit_logs_document_id_fkey",
        "audit_logs",
        type_="foreignkey",
    )


def downgrade() -> None:
    """Restore the original foreign keys."""

    op.create_foreign_key(
        "audit_logs_user_id_fkey",
        "audit_logs",
        "users",
        ["user_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_foreign_key(
        "audit_logs_organization_id_fkey",
        "audit_logs",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_foreign_key(
        "audit_logs_document_id_fkey",
        "audit_logs",
        "documents",
        ["document_id"],
        ["id"],
        ondelete="SET NULL",
    )
