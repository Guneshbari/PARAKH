"""Merge document verification and student/governance migration heads.

Revision ID: a1b2c3d4e5f6
Revises: e7f5b0c34d16, f1a2b3c4d5e6
Create Date: 2026-12-30 20:20:00.000000
"""
from typing import Sequence, Union

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = ("e7f5b0c34d16", "f1a2b3c4d5e6")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """No-op merge revision uniting the two independent migration heads."""
    pass


def downgrade() -> None:
    """No-op merge downgrade."""
    pass
