"""Repository layer for FlexiCredit Adaptive Repayment Optimization (Priority 6)."""
from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from app.models.repayment import RepaymentOptimizationRun, RepaymentPlanCandidate
from app.repositories.base import BaseRepository


class RepaymentOptimizationRepository(BaseRepository[RepaymentOptimizationRun]):
    """Data-access repository for RepaymentOptimizationRun and RepaymentPlanCandidate."""

    def __init__(self, db: Optional[Session] = None) -> None:
        super().__init__(RepaymentOptimizationRun, db=db)

    def get_by_applicant(
        self,
        applicant_profile_id: UUID,
        *,
        limit: int = 20,
        offset: int = 0,
        db: Optional[Session] = None,
    ) -> List[RepaymentOptimizationRun]:
        session = self._get_db(db)
        return (
            session.query(RepaymentOptimizationRun)
            .options(joinedload(RepaymentOptimizationRun.plans))
            .filter(RepaymentOptimizationRun.applicant_profile_id == applicant_profile_id)
            .order_by(RepaymentOptimizationRun.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    def get_with_plans(
        self,
        optimization_id: UUID,
        *,
        db: Optional[Session] = None,
    ) -> Optional[RepaymentOptimizationRun]:
        session = self._get_db(db)
        return (
            session.query(RepaymentOptimizationRun)
            .options(joinedload(RepaymentOptimizationRun.plans))
            .filter(RepaymentOptimizationRun.id == optimization_id)
            .first()
        )

    def get_plan_for_run(
        self,
        optimization_id: UUID,
        plan_id: UUID,
        *,
        db: Optional[Session] = None,
    ) -> Optional[RepaymentPlanCandidate]:
        session = self._get_db(db)
        return (
            session.query(RepaymentPlanCandidate)
            .filter(
                RepaymentPlanCandidate.optimization_run_id == optimization_id,
                RepaymentPlanCandidate.id == plan_id,
            )
            .first()
        )
