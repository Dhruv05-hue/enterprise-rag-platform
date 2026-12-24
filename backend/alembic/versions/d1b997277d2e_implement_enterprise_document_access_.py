
"""implement enterprise document access control

Revision ID: d1b997277d2e
Revises:
Create Date: 2026-12-20
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers.
revision: str = "d1b997277d2e"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:

    # --------------------------------------------------
    # 1. Create organizations table
    # --------------------------------------------------

    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
    )

    op.create_index(
        "ix_organizations_id",
        "organizations",
        ["id"],
    )

    op.create_index(
        "ix_organizations_slug",
        "organizations",
        ["slug"],
        unique=True,
    )

    # --------------------------------------------------
    # 2. Create organization memberships table
    # --------------------------------------------------

    op.create_table(
        "organization_memberships",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(50), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_org_membership_user",
            ondelete="CASCADE",
        ),

        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_org_membership_organization",
            ondelete="CASCADE",
        ),

        sa.UniqueConstraint(
            "user_id",
            "organization_id",
            name="uq_user_organization_membership",
        ),
    )

    op.create_index(
        "ix_organization_memberships_id",
        "organization_memberships",
        ["id"],
    )

    op.create_index(
        "ix_organization_memberships_user_id",
        "organization_memberships",
        ["user_id"],
    )

    op.create_index(
        "ix_organization_memberships_organization_id",
        "organization_memberships",
        ["organization_id"],
    )

    # --------------------------------------------------
    # 3. Create Legacy Workspace
    # --------------------------------------------------

    # Using static SQL makes this work in both offline
    # and online Alembic migration modes.

    op.execute("""
        INSERT INTO organizations
            (name, slug, is_active, created_at)
        VALUES
            (
                'Legacy Workspace',
                'legacy-workspace',
                TRUE,
                CURRENT_TIMESTAMP
            );
    """)

    # --------------------------------------------------
    # 4. Extend document_permissions
    # --------------------------------------------------

    op.add_column(
        "document_permissions",
        sa.Column(
            "granted_by_user_id",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.add_column(
        "document_permissions",
        sa.Column(
            "revoked_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_document_permissions_granted_by_user",
        "document_permissions",
        "users",
        ["granted_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_index(
        "ix_document_permissions_granted_by_user_id",
        "document_permissions",
        ["granted_by_user_id"],
    )

    # Remove previous unique constraint.
    op.drop_constraint(
        "uq_user_document_permission",
        "document_permissions",
        type_="unique",
    )

    # Allow only one active permission per user/document.
    # Historical revoked permissions can remain in the table.

    op.create_index(
        "uq_active_user_document_permission",
        "document_permissions",
        ["user_id", "document_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )

    op.create_check_constraint(
        "ck_document_permission_level",
        "document_permissions",
        "permission IN ('read', 'write', 'manage')",
    )

    # --------------------------------------------------
    # 5. Add document ownership columns
    # --------------------------------------------------

    # Add these as nullable first because existing documents
    # need to be backfilled before NOT NULL is enforced.

    op.add_column(
        "documents",
        sa.Column(
            "ownership_type",
            sa.String(20),
            nullable=True,
        ),
    )

    op.add_column(
        "documents",
        sa.Column(
            "owner_user_id",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.add_column(
        "documents",
        sa.Column(
            "organization_id",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.add_column(
        "documents",
        sa.Column(
            "uploaded_by_user_id",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.add_column(
        "documents",
        sa.Column(
            "access_scope",
            sa.String(30),
            nullable=True,
        ),
    )

    # --------------------------------------------------
    # 6. Backfill existing documents
    # --------------------------------------------------

    # All existing documents are assigned to Legacy Workspace.
    # Their previous uploader is unknown, so uploaded_by_user_id
    # remains NULL.
    #
    # Existing documents are restricted by default.

    op.execute("""
        UPDATE documents
        SET
            ownership_type = 'organization',
            organization_id = (
                SELECT id
                FROM organizations
                WHERE slug = 'legacy-workspace'
            ),
            access_scope = 'restricted',
            owner_user_id = NULL,
            uploaded_by_user_id = NULL;
    """)

    # --------------------------------------------------
    # 7. Enforce required ownership fields
    # --------------------------------------------------

    op.alter_column(
        "documents",
        "ownership_type",
        existing_type=sa.String(20),
        nullable=False,
    )

    op.alter_column(
        "documents",
        "access_scope",
        existing_type=sa.String(30),
        nullable=False,
    )

    # --------------------------------------------------
    # 8. Add ownership integrity constraint
    # --------------------------------------------------

    op.create_check_constraint(
        "ck_document_ownership",
        "documents",
        """
        (
            ownership_type = 'user'
            AND owner_user_id IS NOT NULL
            AND organization_id IS NULL
        )
        OR
        (
            ownership_type = 'organization'
            AND organization_id IS NOT NULL
            AND owner_user_id IS NULL
        )
        """,
    )

    # --------------------------------------------------
    # 9. Add document foreign keys
    # --------------------------------------------------

    op.create_foreign_key(
        "fk_documents_owner_user",
        "documents",
        "users",
        ["owner_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_foreign_key(
        "fk_documents_organization",
        "documents",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_foreign_key(
        "fk_documents_uploaded_by_user",
        "documents",
        "users",
        ["uploaded_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # --------------------------------------------------
    # 10. Replace global SHA-256 uniqueness
    # --------------------------------------------------

    # Previously SHA-256 was globally unique.
    # Now uniqueness is scoped to the owner or organization.

    op.drop_index(
        "ix_documents_sha256",
        table_name="documents",
    )

    # Retain a normal index for hash lookups.
    op.create_index(
        "ix_documents_sha256",
        "documents",
        ["sha256"],
        unique=False,
    )

    op.create_index(
        "ix_documents_organization_id",
        "documents",
        ["organization_id"],
    )

    op.create_index(
        "ix_documents_owner_user_id",
        "documents",
        ["owner_user_id"],
    )

    op.create_index(
        "ix_documents_uploaded_by_user_id",
        "documents",
        ["uploaded_by_user_id"],
    )

    # Organization-owned document uniqueness.
    op.create_index(
        "uq_organization_document_sha256",
        "documents",
        ["organization_id", "sha256"],
        unique=True,
        postgresql_where=sa.text(
            "ownership_type = 'organization'"
        ),
    )

    # User-owned document uniqueness.
    op.create_index(
        "uq_user_document_sha256",
        "documents",
        ["owner_user_id", "sha256"],
        unique=True,
        postgresql_where=sa.text(
            "ownership_type = 'user'"
        ),
    )


def downgrade() -> None:

    # --------------------------------------------------
    # 1. Remove document ownership constraints
    # --------------------------------------------------

    op.drop_index(
        "uq_user_document_sha256",
        table_name="documents",
    )

    op.drop_index(
        "uq_organization_document_sha256",
        table_name="documents",
    )

    op.drop_index(
        "ix_documents_uploaded_by_user_id",
        table_name="documents",
    )

    op.drop_index(
        "ix_documents_owner_user_id",
        table_name="documents",
    )

    op.drop_index(
        "ix_documents_organization_id",
        table_name="documents",
    )

    op.drop_constraint(
        "fk_documents_uploaded_by_user",
        "documents",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_documents_owner_user",
        "documents",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_documents_organization",
        "documents",
        type_="foreignkey",
    )

    op.drop_constraint(
        "ck_document_ownership",
        "documents",
        type_="check",
    )

    # Restore original global hash uniqueness.
    op.drop_index(
        "ix_documents_sha256",
        table_name="documents",
    )

    op.create_index(
        "ix_documents_sha256",
        "documents",
        ["sha256"],
        unique=True,
    )

    op.drop_column("documents", "access_scope")
    op.drop_column("documents", "uploaded_by_user_id")
    op.drop_column("documents", "organization_id")
    op.drop_column("documents", "owner_user_id")
    op.drop_column("documents", "ownership_type")

    # --------------------------------------------------
    # 2. Restore document permissions
    # --------------------------------------------------

    op.drop_constraint(
        "ck_document_permission_level",
        "document_permissions",
        type_="check",
    )

    op.drop_index(
        "uq_active_user_document_permission",
        table_name="document_permissions",
    )

    op.create_unique_constraint(
        "uq_user_document_permission",
        "document_permissions",
        ["user_id", "document_id"],
    )

    op.drop_index(
        "ix_document_permissions_granted_by_user_id",
        table_name="document_permissions",
    )

    op.drop_constraint(
        "fk_document_permissions_granted_by_user",
        "document_permissions",
        type_="foreignkey",
    )

    op.drop_column(
        "document_permissions",
        "revoked_at",
    )

    op.drop_column(
        "document_permissions",
        "granted_by_user_id",
    )

    # --------------------------------------------------
    # 3. Remove organization memberships
    # --------------------------------------------------

    op.drop_index(
        "ix_organization_memberships_organization_id",
        table_name="organization_memberships",
    )

    op.drop_index(
        "ix_organization_memberships_user_id",
        table_name="organization_memberships",
    )

    op.drop_index(
        "ix_organization_memberships_id",
        table_name="organization_memberships",
    )

    op.drop_table("organization_memberships")

    # --------------------------------------------------
    # 4. Remove organizations
    # --------------------------------------------------

    op.drop_index(
        "ix_organizations_slug",
        table_name="organizations",
    )

    op.drop_index(
        "ix_organizations_id",
        table_name="organizations",
    )

    op.drop_table("organizations")
