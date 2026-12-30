"""Add check_consent_has_owner constraint to consents table.

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-30 20:21:00.000000
"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Prevent orphaned consent rows with neither application_id nor applicant_profile_id."""
    op.create_check_constraint(
        "check_consent_has_owner",
        "consents",
        "application_id IS NOT NULL OR applicant_profile_id IS NOT NULL",
    )


def downgrade() -> None:
    """Remove check_consent_has_owner constraint from consents."""
    op.drop_constraint("check_consent_has_owner", "consents", type_="check")
