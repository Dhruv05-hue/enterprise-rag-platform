"""add rq job id to ingestion jobs

Revision ID: 64eff8a4659d
Revises: 9c9991914af0
Create Date: 2026-12-23 02:22:06.913298

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '64eff8a4659d'
down_revision: Union[str, Sequence[str], None] = '9c9991914af0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "ingestion_jobs",
        sa.Column("rq_job_id", sa.String(length=100), nullable=True)
    )

    op.create_unique_constraint(
        "uq_ingestion_jobs_rq_job_id",
        "ingestion_jobs",
        ["rq_job_id"]
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_ingestion_jobs_rq_job_id",
        "ingestion_jobs",
        type_="unique"
    )

    op.drop_column(
        "ingestion_jobs",
        "rq_job_id"
    )
