"""Repositories for normalized IncomeSource and IncomeEvent entities."""
from datetime import datetime
from typing import List, Optional, Union
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models.income import IncomeEvent, IncomeSource
from app.repositories.base import BaseRepository


class IncomeSourceRepository(BaseRepository[IncomeSource]):
    """Data access layer for IncomeSource."""

    def __init__(self, db: Optional[Session] = None) -> None:
        super().__init__(IncomeSource, db=db)

    def get_by_applicant(
        self,
        applicant_profile_id: Union[UUID, str],
        limit: int = 100,
        offset: int = 0,
        db: Optional[Session] = None,
    ) -> List[IncomeSource]:
        session = self._get_db(db)
        stmt = (
            select(IncomeSource)
            .where(IncomeSource.applicant_profile_id == applicant_profile_id)
            .order_by(IncomeSource.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(session.scalars(stmt).all())


class IncomeEventRepository(BaseRepository[IncomeEvent]):
    """Data access layer for IncomeEvent with indexed time-window & idempotency queries."""

    def __init__(self, db: Optional[Session] = None) -> None:
        super().__init__(IncomeEvent, db=db)

    def get_by_idempotency_key(
        self,
        income_source_id: Union[UUID, str],
        idempotency_key: str,
        db: Optional[Session] = None,
    ) -> Optional[IncomeEvent]:
        session = self._get_db(db)
        stmt = select(IncomeEvent).where(
            and_(
                IncomeEvent.income_source_id == income_source_id,
                IncomeEvent.idempotency_key == idempotency_key,
            )
        )
        return session.scalars(stmt).first()

    def get_by_source(
        self,
        income_source_id: Union[UUID, str],
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
        limit: int = 200,
        offset: int = 0,
        db: Optional[Session] = None,
    ) -> List[IncomeEvent]:
        session = self._get_db(db)
        conditions = [IncomeEvent.income_source_id == income_source_id]
        if window_start is not None:
            conditions.append(IncomeEvent.occurred_at_utc >= window_start)
        if window_end is not None:
            conditions.append(IncomeEvent.occurred_at_utc < window_end)
        stmt = (
            select(IncomeEvent)
            .where(and_(*conditions))
            .order_by(IncomeEvent.occurred_at_utc.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(session.scalars(stmt).all())

    def get_by_applicant_window(
        self,
        applicant_profile_id: Union[UUID, str],
        window_start: datetime,
        window_end: datetime,
        limit: int = 1000,
        db: Optional[Session] = None,
    ) -> List[IncomeEvent]:
        session = self._get_db(db)
        stmt = (
            select(IncomeEvent)
            .where(
                and_(
                    IncomeEvent.applicant_profile_id == applicant_profile_id,
                    IncomeEvent.occurred_at_utc >= window_start,
                    IncomeEvent.occurred_at_utc < window_end,
                )
            )
            .order_by(IncomeEvent.occurred_at_utc.asc())
            .limit(limit)
        )
        return list(session.scalars(stmt).all())
