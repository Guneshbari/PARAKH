"""Add income_simulation_runs table for FlexiCredit Priority 3.

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-12-31 13:10:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str], None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create income_simulation_runs table with constraints and indexes."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

    op.create_table(
        "income_simulation_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("applicant_profile_id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("horizon", sa.String(length=20), nullable=False),
        sa.Column("granularity", sa.String(length=20), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("random_algorithm", sa.String(length=80), nullable=False),
        sa.Column("engine_version", sa.String(length=80), nullable=False),
        sa.Column("assumption_version", sa.String(length=80), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("business_timezone", sa.String(length=64), nullable=False),
        sa.Column("observation_window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observation_window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data_sufficiency", sa.String(length=30), nullable=False),
        sa.Column("confidence_label", sa.String(length=20), nullable=False),
        sa.Column("fixed_baseline_monthly", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("optimistic_total_earned", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("expected_total_earned", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("stress_total_earned", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("input_snapshot", json_type, nullable=True),
        sa.Column("assumptions_snapshot", json_type, nullable=True),
        sa.Column("result_payload", json_type, nullable=True),
        sa.Column("limitations", json_type, nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("seed >= 0", name="check_simulation_nonnegative_seed"),
        sa.CheckConstraint(
            "observation_window_end > observation_window_start",
            name="check_simulation_valid_obs_window",
        ),
        sa.ForeignKeyConstraint(["applicant_profile_id"], ["applicant_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_income_simulation_runs_applicant_profile_id", "income_simulation_runs", ["applicant_profile_id"])
    op.create_index("ix_income_simulation_runs_application_id", "income_simulation_runs", ["application_id"])
    op.create_index("ix_sim_runs_applicant_created", "income_simulation_runs", ["applicant_profile_id", "created_at"])
    op.create_index("ix_sim_runs_application_created", "income_simulation_runs", ["application_id", "created_at"])
    op.create_index("ix_sim_runs_status", "income_simulation_runs", ["status"])


def downgrade() -> None:
    """Drop income_simulation_runs table."""
    op.drop_table("income_simulation_runs")
