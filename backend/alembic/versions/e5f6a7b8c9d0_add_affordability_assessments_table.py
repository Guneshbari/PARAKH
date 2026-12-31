"""Add affordability_assessments table for FlexiCredit Priority 4.

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-12-31 13:25:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "e5f6a7b8c9d0"
down_revision: Union[str, Sequence[str], None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create affordability_assessments table with constraints and indexes."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

    op.create_table(
        "affordability_assessments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("applicant_profile_id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=True),
        sa.Column("simulation_run_id", sa.Uuid(), nullable=True),
        sa.Column("applicant_segment", sa.String(length=30), nullable=False),
        sa.Column("classification", sa.String(length=60), nullable=False),
        sa.Column("evidence_sufficient", sa.Boolean(), nullable=False),
        sa.Column("policy_version", sa.String(length=80), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("proposed_emi", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("max_sustainable_emi_expected", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("max_sustainable_emi_stress", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("required_minimum_liquidity_reserve", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("eligible_liquid_reserves", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("input_snapshot", json_type, nullable=True),
        sa.Column("assumptions_snapshot", json_type, nullable=True),
        sa.Column("scenario_breakdown", json_type, nullable=True),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("limitations", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("proposed_emi > 0", name="check_affordability_positive_emi"),
        sa.ForeignKeyConstraint(["applicant_profile_id"], ["applicant_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["simulation_run_id"], ["income_simulation_runs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_affordability_assessments_applicant_profile_id", "affordability_assessments", ["applicant_profile_id"])
    op.create_index("ix_affordability_assessments_application_id", "affordability_assessments", ["application_id"])
    op.create_index("ix_affordability_assessments_simulation_run_id", "affordability_assessments", ["simulation_run_id"])
    op.create_index("ix_affordability_applicant_created", "affordability_assessments", ["applicant_profile_id", "created_at"])
    op.create_index("ix_affordability_application_created", "affordability_assessments", ["application_id", "created_at"])
    op.create_index("ix_affordability_classification", "affordability_assessments", ["classification"])


def downgrade() -> None:
    """Drop affordability_assessments table."""
    op.drop_table("affordability_assessments")
