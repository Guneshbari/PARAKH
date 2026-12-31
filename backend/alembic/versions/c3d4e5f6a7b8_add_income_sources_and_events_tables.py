"""Add income_sources and income_events tables for FlexiCredit Priority 2.

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-12-31 12:55:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, Sequence[str], None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create income_sources and income_events tables with constraints and indexes."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

    op.create_table(
        "income_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("applicant_profile_id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=True),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("source_identifier", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="INR", nullable=False),
        sa.Column("status", sa.String(length=30), server_default="ACTIVE", nullable=False),
        sa.Column("provenance", sa.String(length=50), server_default="SELF_DECLARED", nullable=False),
        sa.Column("verification_status", sa.String(length=50), server_default="UNVERIFIED", nullable=False),
        sa.Column("expected_cadence_days", sa.Integer(), nullable=True),
        sa.Column("evidence_reference", sa.String(length=500), nullable=True),
        sa.Column("observation_metadata", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["applicant_profile_id"], ["applicant_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_income_sources_applicant_profile_id", "income_sources", ["applicant_profile_id"])
    op.create_index("ix_income_sources_application_id", "income_sources", ["application_id"])
    op.create_index("ix_income_sources_applicant_status", "income_sources", ["applicant_profile_id", "status"])
    op.create_index("ix_income_sources_category", "income_sources", ["category"])

    op.create_table(
        "income_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("income_source_id", sa.Uuid(), nullable=False),
        sa.Column("applicant_profile_id", sa.Uuid(), nullable=False),
        sa.Column("external_event_id", sa.String(length=160), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=30), server_default="PAYOUT", nullable=False),
        sa.Column("status", sa.String(length=30), server_default="SETTLED", nullable=False),
        sa.Column("gross_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="INR", nullable=False),
        sa.Column("normalized_amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("normalized_currency", sa.String(length=3), nullable=True),
        sa.Column("conversion_rate", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("normalization_method", sa.String(length=80), nullable=True),
        sa.Column("earning_period_start", sa.Date(), nullable=True),
        sa.Column("earning_period_end", sa.Date(), nullable=True),
        sa.Column("occurred_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("settled_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("original_timezone_offset", sa.String(length=16), nullable=True),
        sa.Column("provenance", sa.String(length=50), server_default="SELF_DECLARED", nullable=False),
        sa.Column("verification_status", sa.String(length=50), server_default="UNVERIFIED", nullable=False),
        sa.Column("data_quality_flags", json_type, nullable=True),
        sa.Column("event_metadata", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("gross_amount > 0", name="check_income_event_positive_gross"),
        sa.CheckConstraint(
            "normalized_amount IS NULL OR normalized_amount >= 0",
            name="check_income_event_nonnegative_normalized",
        ),
        sa.CheckConstraint(
            "earning_period_end IS NULL OR earning_period_start IS NULL OR earning_period_end >= earning_period_start",
            name="check_income_event_valid_period",
        ),
        sa.ForeignKeyConstraint(["applicant_profile_id"], ["applicant_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["income_source_id"], ["income_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("income_source_id", "idempotency_key", name="uq_income_event_source_idempotency"),
    )
    op.create_index("ix_income_events_income_source_id", "income_events", ["income_source_id"])
    op.create_index("ix_income_events_applicant_profile_id", "income_events", ["applicant_profile_id"])
    op.create_index("ix_income_events_source_occurred", "income_events", ["income_source_id", "occurred_at_utc"])
    op.create_index("ix_income_events_applicant_occurred", "income_events", ["applicant_profile_id", "occurred_at_utc"])
    op.create_index("ix_income_events_status", "income_events", ["status"])


def downgrade() -> None:
    """Drop income_events and income_sources tables."""
    op.drop_table("income_events")
    op.drop_table("income_sources")
