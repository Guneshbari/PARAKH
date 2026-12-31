"""Add repayment_optimization_runs and repayment_plan_candidates tables for Priority 6.

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-12-31 14:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "f6a7b8c9d0e1"
down_revision: Union[str, Sequence[str], None] = "e5f6a7b8c9d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Priority 6 repayment optimization tables with constraints and indexes."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

    op.create_table(
        "repayment_optimization_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("applicant_profile_id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=True),
        sa.Column("affordability_assessment_id", sa.Uuid(), nullable=False),
        sa.Column("simulation_run_id", sa.Uuid(), nullable=True),
        sa.Column("applicant_segment", sa.String(length=30), nullable=False),
        sa.Column("outcome_status", sa.String(length=40), nullable=False),
        sa.Column("policy_version", sa.String(length=80), nullable=False),
        sa.Column("ranking_policy_version", sa.String(length=80), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("total_candidates", sa.Integer(), nullable=False),
        sa.Column("feasible_count", sa.Integer(), nullable=False),
        sa.Column("infeasible_count", sa.Integer(), nullable=False),
        sa.Column("insufficient_evidence_count", sa.Integer(), nullable=False),
        sa.Column("search_space_snapshot", json_type, nullable=False),
        sa.Column("policy_snapshot", json_type, nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("total_candidates >= 0", name="check_rep_opt_nonneg_candidates"),
        sa.CheckConstraint("feasible_count >= 0", name="check_rep_opt_nonneg_feasible"),
        sa.ForeignKeyConstraint(["applicant_profile_id"], ["applicant_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["affordability_assessment_id"], ["affordability_assessments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["simulation_run_id"], ["income_simulation_runs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_repayment_optimization_runs_applicant_profile_id", "repayment_optimization_runs", ["applicant_profile_id"])
    op.create_index("ix_repayment_optimization_runs_application_id", "repayment_optimization_runs", ["application_id"])
    op.create_index("ix_rep_opt_applicant_created", "repayment_optimization_runs", ["applicant_profile_id", "created_at"])
    op.create_index("ix_rep_opt_affordability", "repayment_optimization_runs", ["affordability_assessment_id"])
    op.create_index("ix_rep_opt_simulation", "repayment_optimization_runs", ["simulation_run_id"])

    op.create_table(
        "repayment_plan_candidates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("optimization_run_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_id", sa.String(length=32), nullable=False),
        sa.Column("feasibility_status", sa.String(length=30), nullable=False),
        sa.Column("rank_position", sa.Integer(), nullable=True),
        sa.Column("ranking_score", sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column("is_user_preferred", sa.Boolean(), nullable=False),
        sa.Column("principal", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("annual_interest_rate_pct", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("effective_annual_rate_pct", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("flat_fee", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("percentage_fee_pct", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("fee_treatment", sa.String(length=20), nullable=False),
        sa.Column("total_fees", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("tenure_months", sa.Integer(), nullable=False),
        sa.Column("tenure_periods", sa.Integer(), nullable=False),
        sa.Column("repayment_frequency", sa.String(length=20), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("periodic_installment", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("monthly_equivalent_installment", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total_interest", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total_repayment", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("expected_installment_to_income", sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column("stress_installment_to_income", sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column("expected_total_dti", sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column("stress_total_dti", sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column("expected_headroom", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("stress_headroom", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("liquidity_reserve_headroom", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("constraints_snapshot", json_type, nullable=False),
        sa.Column("ranking_breakdown", json_type, nullable=True),
        sa.Column("schedule_entries", json_type, nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("principal >= 0", name="check_rep_plan_nonneg_principal"),
        sa.CheckConstraint("tenure_months >= 1", name="check_rep_plan_pos_tenure"),
        sa.ForeignKeyConstraint(["optimization_run_id"], ["repayment_optimization_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("optimization_run_id", "candidate_id", name="uq_rep_plan_run_candidate"),
    )
    op.create_index("ix_repayment_plan_candidates_optimization_run_id", "repayment_plan_candidates", ["optimization_run_id"])
    op.create_index(
        "ix_rep_plan_run_status_rank",
        "repayment_plan_candidates",
        ["optimization_run_id", "feasibility_status", "rank_position"],
    )


def downgrade() -> None:
    """Drop Priority 6 repayment optimization tables."""
    op.drop_index("ix_rep_plan_run_status_rank", table_name="repayment_plan_candidates")
    op.drop_index("ix_repayment_plan_candidates_optimization_run_id", table_name="repayment_plan_candidates")
    op.drop_table("repayment_plan_candidates")

    op.drop_index("ix_rep_opt_simulation", table_name="repayment_optimization_runs")
    op.drop_index("ix_rep_opt_affordability", table_name="repayment_optimization_runs")
    op.drop_index("ix_rep_opt_applicant_created", table_name="repayment_optimization_runs")
    op.drop_index("ix_repayment_optimization_runs_application_id", table_name="repayment_optimization_runs")
    op.drop_index("ix_repayment_optimization_runs_applicant_profile_id", table_name="repayment_optimization_runs")
    op.drop_table("repayment_optimization_runs")
