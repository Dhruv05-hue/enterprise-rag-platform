
"""add email verification and auth otp

Revision ID: 38cfd64c5df4
Revises: 64eff8a4659d
Create Date: 2026-12-25 21:41:49.040848
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "38cfd64c5df4"
down_revision: Union[str, Sequence[str], None] = "64eff8a4659d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create OTP table
    op.create_table(
        "auth_otps",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(length=30), nullable=False),
        sa.Column("otp_hash", sa.String(length=64), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "purpose IN ('email_verification', 'password_reset')",
            name="ck_auth_otp_purpose",
        ),
        sa.CheckConstraint(
            "attempts >= 0",
            name="ck_auth_otp_attempts",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_auth_otps_user_id"),
        "auth_otps",
        ["user_id"],
        unique=False,
    )

    op.create_index(
        "ix_auth_otps_user_purpose_created",
        "auth_otps",
        ["user_id", "purpose", "created_at"],
        unique=False,
    )

    # Existing users are considered verified.
    op.add_column(
        "users",
        sa.Column(
            "email_verified",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
    )

    # New database-level inserts default to unverified.
    op.alter_column(
        "users",
        "email_verified",
        existing_type=sa.Boolean(),
        server_default=sa.text("false"),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.drop_column("users", "email_verified")

    op.drop_index(
        "ix_auth_otps_user_purpose_created",
        table_name="auth_otps",
    )

    op.drop_index(
        op.f("ix_auth_otps_user_id"),
        table_name="auth_otps",
    )

    op.drop_table("auth_otps")
