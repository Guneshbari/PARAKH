"""Repository for persisted FlexiCredit IncomeSimulationRun records."""
from typing import List, Optional, Union
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.simulation import IncomeSimulationRun
from app.repositories.base import BaseRepository


class IncomeSimulationRepository(BaseRepository[IncomeSimulationRun]):
    """Data access layer for IncomeSimulationRun."""

    def __init__(self, db: Optional[Session] = None) -> None:
        super().__init__(IncomeSimulationRun, db=db)

    def get_by_applicant(
        self,
        applicant_profile_id: Union[UUID, str],
        limit: int = 50,
        offset: int = 0,
        db: Optional[Session] = None,
    ) -> List[IncomeSimulationRun]:
        session = self._get_db(db)
        stmt = (
            select(IncomeSimulationRun)
            .where(IncomeSimulationRun.applicant_profile_id == applicant_profile_id)
            .order_by(IncomeSimulationRun.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(session.scalars(stmt).all())
