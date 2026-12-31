"""Add worker_fairness_evaluations table for Priority 8.

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-12-31 15:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create worker_fairness_evaluations table."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

    op.create_table(
        "worker_fairness_evaluations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("dataset_origin", sa.String(length=30), nullable=False),
        sa.Column("fairness_evaluation_version", sa.String(length=80), nullable=False),
        sa.Column("cohort_definition_version", sa.String(length=80), nullable=False),
        sa.Column("metric_contract_version", sa.String(length=80), nullable=False),
        sa.Column("min_sample_size", sa.Integer(), nullable=False),
        sa.Column("total_samples", sa.Integer(), nullable=False),
        sa.Column("cohorts_payload", json_type, nullable=False),
        sa.Column("limitations", json_type, nullable=False),
        sa.Column("governance_disclaimer", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("total_samples >= 0", name="check_fairness_nonneg_samples"),
        sa.CheckConstraint("min_sample_size >= 2", name="check_fairness_min_sample_ge_2"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fairness_origin_created", "worker_fairness_evaluations", ["dataset_origin", "created_at"])


def downgrade() -> None:
    """Drop worker_fairness_evaluations table."""
    op.drop_index("ix_fairness_origin_created", table_name="worker_fairness_evaluations")
    op.drop_table("worker_fairness_evaluations")
