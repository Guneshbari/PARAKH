"""SQLAlchemy persistence model for Versioned Worker-Type Fairness Evaluations (Priority 8)."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.flexicredit.fairness.categories import DatasetOrigin
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class WorkerFairnessEvaluation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable persisted record of a read-only worker-type fairness evaluation."""

    __tablename__ = "worker_fairness_evaluations"
    __table_args__ = (
        CheckConstraint("total_samples >= 0", name="check_fairness_nonneg_samples"),
        CheckConstraint("min_sample_size >= 2", name="check_fairness_min_sample_ge_2"),
        Index("ix_fairness_origin_created", "dataset_origin", "created_at"),
    )

    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    dataset_origin: Mapped[DatasetOrigin] = mapped_column(
        Enum(DatasetOrigin, native_enum=False, length=30),
        nullable=False,
    )
    fairness_evaluation_version: Mapped[str] = mapped_column(String(80), nullable=False)
    cohort_definition_version: Mapped[str] = mapped_column(String(80), nullable=False)
    metric_contract_version: Mapped[str] = mapped_column(String(80), nullable=False)
    min_sample_size: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    total_samples: Mapped[int] = mapped_column(Integer, nullable=False)

    cohorts_payload: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    limitations: Mapped[List[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    governance_disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
