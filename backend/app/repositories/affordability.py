"""Repository for persisted FlexiCredit AffordabilityAssessment records."""
from typing import List, Optional, Union
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.affordability import AffordabilityAssessment
from app.repositories.base import BaseRepository


class AffordabilityAssessmentRepository(BaseRepository[AffordabilityAssessment]):
    """Data access layer for AffordabilityAssessment."""

    def __init__(self, db: Optional[Session] = None) -> None:
        super().__init__(AffordabilityAssessment, db=db)

    def get_by_applicant(
        self,
        applicant_profile_id: Union[UUID, str],
        limit: int = 50,
        offset: int = 0,
        db: Optional[Session] = None,
    ) -> List[AffordabilityAssessment]:
        session = self._get_db(db)
        stmt = (
            select(AffordabilityAssessment)
            .where(AffordabilityAssessment.applicant_profile_id == applicant_profile_id)
            .order_by(AffordabilityAssessment.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(session.scalars(stmt).all())
