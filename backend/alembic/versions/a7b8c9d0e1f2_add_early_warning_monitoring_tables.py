"""Add early-warning financial stress monitoring tables for Priority 7.

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-12-31 14:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, Sequence[str], None] = "f6a7b8c9d0e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Priority 7 monitoring tables with deduplication constraints and indexes."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

    op.create_table(
        "monitoring_evaluation_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("applicant_profile_id", sa.Uuid(), nullable=False),
        sa.Column("applicant_segment", sa.String(length=30), nullable=False),
        sa.Column("monitoring_policy_version", sa.String(length=80), nullable=False),
        sa.Column("severity_policy_version", sa.String(length=80), nullable=False),
        sa.Column("deduplication_policy_version", sa.String(length=80), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("as_of_date", sa.Date(), nullable=False),
        sa.Column("execution_status", sa.String(length=30), nullable=False),
        sa.Column("triggered_count", sa.Integer(), nullable=False),
        sa.Column("normal_count", sa.Integer(), nullable=False),
        sa.Column("insufficient_evidence_count", sa.Integer(), nullable=False),
        sa.Column("signals_snapshot", json_type, nullable=False),
        sa.Column("policy_snapshot", json_type, nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("triggered_count >= 0", name="check_mon_eval_nonneg_triggered"),
        sa.ForeignKeyConstraint(["applicant_profile_id"], ["applicant_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_monitoring_evaluation_runs_applicant_profile_id", "monitoring_evaluation_runs", ["applicant_profile_id"])
    op.create_index("ix_mon_eval_applicant_created", "monitoring_evaluation_runs", ["applicant_profile_id", "created_at"])

    op.create_table(
        "financial_warnings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("applicant_profile_id", sa.Uuid(), nullable=False),
        sa.Column("latest_evaluation_id", sa.Uuid(), nullable=True),
        sa.Column("applicant_segment", sa.String(length=30), nullable=False),
        sa.Column("signal_code", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("deduplication_key", sa.String(length=64), nullable=False),
        sa.Column("last_evidence_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("source_context", sa.String(length=120), nullable=False),
        sa.Column("observed_value", sa.String(length=64), nullable=True),
        sa.Column("baseline_value", sa.String(length=64), nullable=True),
        sa.Column("threshold_value", sa.String(length=64), nullable=True),
        sa.Column("percentage_change", sa.String(length=32), nullable=True),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("window_start", sa.Date(), nullable=False),
        sa.Column("window_end", sa.Date(), nullable=False),
        sa.Column("evidence_fresh", sa.Boolean(), nullable=False),
        sa.Column("monitoring_policy_version", sa.String(length=80), nullable=False),
        sa.Column("source_identifiers", json_type, nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("acknowledged_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["applicant_profile_id"], ["applicant_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["latest_evaluation_id"], ["monitoring_evaluation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["acknowledged_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("applicant_profile_id", "deduplication_key", name="uq_fin_warning_dedup_key"),
    )
    op.create_index("ix_financial_warnings_applicant_profile_id", "financial_warnings", ["applicant_profile_id"])
    op.create_index("ix_fin_warning_applicant_status", "financial_warnings", ["applicant_profile_id", "status"])
    op.create_index("ix_fin_warning_severity", "financial_warnings", ["severity"])

    op.create_table(
        "financial_warning_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("warning_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=30), nullable=False),
        sa.Column("previous_severity", sa.String(length=20), nullable=True),
        sa.Column("new_severity", sa.String(length=20), nullable=False),
        sa.Column("previous_status", sa.String(length=20), nullable=True),
        sa.Column("new_status", sa.String(length=20), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("evidence_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["warning_id"], ["financial_warnings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_financial_warning_events_warning_id", "financial_warning_events", ["warning_id"])
    op.create_index("ix_fin_warn_event_warning_created", "financial_warning_events", ["warning_id", "created_at"])

    op.create_table(
        "warning_notifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("warning_id", sa.Uuid(), nullable=False),
        sa.Column("applicant_profile_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("event_type", sa.String(length=30), nullable=False),
        sa.Column("evidence_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("preview_message", sa.String(length=280), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_suppressed", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["warning_id"], ["financial_warnings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["applicant_profile_id"], ["applicant_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("warning_id", "event_type", "evidence_fingerprint", name="uq_warning_notif_idemp"),
    )
    op.create_index("ix_warning_notifications_warning_id", "warning_notifications", ["warning_id"])
    op.create_index("ix_warning_notifications_applicant_profile_id", "warning_notifications", ["applicant_profile_id"])
    op.create_index("ix_warn_notif_applicant_read", "warning_notifications", ["applicant_profile_id", "is_read"])


def downgrade() -> None:
    """Drop Priority 7 monitoring tables."""
    op.drop_index("ix_warn_notif_applicant_read", table_name="warning_notifications")
    op.drop_index("ix_warning_notifications_applicant_profile_id", table_name="warning_notifications")
    op.drop_index("ix_warning_notifications_warning_id", table_name="warning_notifications")
    op.drop_table("warning_notifications")

    op.drop_index("ix_fin_warn_event_warning_created", table_name="financial_warning_events")
    op.drop_index("ix_financial_warning_events_warning_id", table_name="financial_warning_events")
    op.drop_table("financial_warning_events")

    op.drop_index("ix_fin_warning_severity", table_name="financial_warnings")
    op.drop_index("ix_fin_warning_applicant_status", table_name="financial_warnings")
    op.drop_index("ix_financial_warnings_applicant_profile_id", table_name="financial_warnings")
    op.drop_table("financial_warnings")

    op.drop_index("ix_mon_eval_applicant_created", table_name="monitoring_evaluation_runs")
    op.drop_index("ix_monitoring_evaluation_runs_applicant_profile_id", table_name="monitoring_evaluation_runs")
    op.drop_table("monitoring_evaluation_runs")
