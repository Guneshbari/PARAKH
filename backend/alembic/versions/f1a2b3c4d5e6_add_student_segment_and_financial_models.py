"""add_student_segment_and_financial_models

Revision ID: f1a2b3c4d5e6
Revises: e0f1a2b3c4d5
Create Date: 2026-12-20 00:18:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "e0f1a2b3c4d5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add applicant_segment to applicant_profiles and create student financial tables."""
    with op.batch_alter_table("applicant_profiles") as batch_op:
        batch_op.add_column(
            sa.Column(
                "applicant_segment",
                sa.String(length=30),
                nullable=False,
                server_default="GIG_WORKER",
            )
        )
        batch_op.alter_column(
            "gig_work_type",
            existing_type=sa.String(length=100),
            nullable=True,
        )
        batch_op.create_index(
            op.f("ix_applicant_profiles_applicant_segment"),
            ["applicant_segment"],
            unique=False,
        )

    op.create_table(
        "student_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("applicant_profile_id", sa.Uuid(), nullable=False),
        sa.Column("institution_name", sa.String(length=255), nullable=False),
        sa.Column("institution_type", sa.String(length=100), nullable=True),
        sa.Column("course_or_programme", sa.String(length=255), nullable=False),
        sa.Column("degree", sa.String(length=120), nullable=True),
        sa.Column("academic_year", sa.Integer(), nullable=True),
        sa.Column("semester", sa.Integer(), nullable=True),
        sa.Column(
            "enrolment_status",
            sa.String(length=50),
            server_default="ENROLLED",
            nullable=False,
        ),
        sa.Column("expected_graduation_date", sa.Date(), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("expected_repayment_source", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["applicant_profile_id"],
            ["applicant_profiles.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("applicant_profile_id"),
    )
    op.create_index(
        op.f("ix_student_profiles_applicant_profile_id"),
        "student_profiles",
        ["applicant_profile_id"],
        unique=True,
    )

    op.create_table(
        "student_funding_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_profile_id", sa.Uuid(), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("provider_or_source", sa.String(length=255), nullable=False),
        sa.Column("support_category", sa.String(length=120), nullable=True),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "frequency",
            sa.String(length=30),
            server_default="MONTHLY",
            nullable=False,
        ),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("payment_status", sa.String(length=50), nullable=True),
        sa.Column("payment_regularity", sa.String(length=50), nullable=True),
        sa.Column("expected_continuity", sa.String(length=50), nullable=True),
        sa.Column("evidence_reference", sa.String(length=500), nullable=True),
        sa.Column(
            "evidence_provenance",
            sa.String(length=50),
            server_default="SELF_DECLARED",
            nullable=False,
        ),
        sa.Column(
            "verification_status",
            sa.String(length=50),
            server_default="UNVERIFIED",
            nullable=False,
        ),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("amount > 0", name="check_student_funding_positive_amount"),
        sa.ForeignKeyConstraint(
            ["student_profile_id"],
            ["student_profiles.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_student_funding_records_student_profile_id"),
        "student_funding_records",
        ["student_profile_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_student_funding_records_source_type"),
        "student_funding_records",
        ["source_type"],
        unique=False,
    )

    op.create_table(
        "student_expense_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_profile_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "frequency",
            sa.String(length=30),
            server_default="MONTHLY",
            nullable=False,
        ),
        sa.Column(
            "is_debt_obligation",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("evidence_reference", sa.String(length=500), nullable=True),
        sa.Column(
            "evidence_provenance",
            sa.String(length=50),
            server_default="SELF_DECLARED",
            nullable=False,
        ),
        sa.Column(
            "verification_status",
            sa.String(length=50),
            server_default="UNVERIFIED",
            nullable=False,
        ),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("amount >= 0", name="check_student_expense_nonnegative_amount"),
        sa.ForeignKeyConstraint(
            ["student_profile_id"],
            ["student_profiles.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_student_expense_records_student_profile_id"),
        "student_expense_records",
        ["student_profile_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_student_expense_records_category"),
        "student_expense_records",
        ["category"],
        unique=False,
    )

    op.create_table(
        "student_liquidity_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_profile_id", sa.Uuid(), nullable=False),
        sa.Column(
            "reserve_type",
            sa.String(length=50),
            server_default="SAVINGS",
            nullable=False,
        ),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("balance", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("as_of_date", sa.Date(), nullable=True),
        sa.Column("evidence_reference", sa.String(length=500), nullable=True),
        sa.Column(
            "evidence_provenance",
            sa.String(length=50),
            server_default="SELF_DECLARED",
            nullable=False,
        ),
        sa.Column(
            "verification_status",
            sa.String(length=50),
            server_default="UNVERIFIED",
            nullable=False,
        ),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("balance >= 0", name="check_student_liquidity_nonnegative_balance"),
        sa.ForeignKeyConstraint(
            ["student_profile_id"],
            ["student_profiles.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_student_liquidity_records_student_profile_id"),
        "student_liquidity_records",
        ["student_profile_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop student financial tables and revert applicant_profiles segment column."""
    op.drop_index(
        op.f("ix_student_liquidity_records_student_profile_id"),
        table_name="student_liquidity_records",
    )
    op.drop_table("student_liquidity_records")

    op.drop_index(
        op.f("ix_student_expense_records_category"),
        table_name="student_expense_records",
    )
    op.drop_index(
        op.f("ix_student_expense_records_student_profile_id"),
        table_name="student_expense_records",
    )
    op.drop_table("student_expense_records")

    op.drop_index(
        op.f("ix_student_funding_records_source_type"),
        table_name="student_funding_records",
    )
    op.drop_index(
        op.f("ix_student_funding_records_student_profile_id"),
        table_name="student_funding_records",
    )
    op.drop_table("student_funding_records")

    op.drop_index(
        op.f("ix_student_profiles_applicant_profile_id"),
        table_name="student_profiles",
    )
    op.drop_table("student_profiles")

    with op.batch_alter_table("applicant_profiles") as batch_op:
        batch_op.drop_index(op.f("ix_applicant_profiles_applicant_segment"))
        batch_op.drop_column("applicant_segment")
        batch_op.alter_column(
            "gig_work_type",
            existing_type=sa.String(length=100),
            nullable=False,
        )
