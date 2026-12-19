"""Pydantic schemas for ApplicantProfile entity."""
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator
from app.models.applicant import ApplicantSegment


class ApplicantProfileBase(BaseModel):
    """Base fields for applicant profile (gig worker or student)."""

    applicant_segment: ApplicantSegment = Field(
        default=ApplicantSegment.GIG_WORKER,
        description="Applicant segment discriminator: GIG_WORKER or STUDENT",
    )
    gig_work_type: Optional[str] = Field(
        None,
        min_length=2,
        max_length=100,
        description="Type of platform/gig work (required for GIG_WORKER, optional for STUDENT)",
    )
    years_working: Optional[Decimal] = Field(
        None,
        ge=0,
        le=50,
        description="Experience in platform work in years",
    )
    average_working_days: Optional[int] = Field(
        None,
        ge=0,
        le=31,
        description="Average active working days per month",
    )
    business_or_loan_purpose: Optional[str] = Field(
        None,
        max_length=255,
        description="Primary commercial, educational, or operational purpose for seeking credit",
    )

    @model_validator(mode="before")
    @classmethod
    def map_incoming_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Accept work_type if gig_work_type is omitted
            if not data.get("gig_work_type") and data.get("work_type"):
                data["gig_work_type"] = str(data["work_type"])
            # Normalize segment string
            seg = data.get("applicant_segment")
            if isinstance(seg, str):
                data["applicant_segment"] = seg.upper().strip()
            # Map experience_months to years_working if years_working is omitted
            if data.get("years_working") is None and data.get("experience_months") is not None:
                try:
                    exp = float(data["experience_months"])
                    data["years_working"] = Decimal(str(round(exp / 12.0, 1)))
                except (ValueError, TypeError):
                    pass
            # Map preferred_loan_purpose to business_or_loan_purpose if omitted
            if not data.get("business_or_loan_purpose") and data.get("preferred_loan_purpose"):
                data["business_or_loan_purpose"] = str(data["preferred_loan_purpose"])[:255]
            # Map average_working_days_per_week to average_working_days if omitted
            if data.get("average_working_days") is None and data.get("average_working_days_per_week") is not None:
                try:
                    days = float(data["average_working_days_per_week"])
                    data["average_working_days"] = min(31, max(0, int(round(days * 4.33))))
                except (ValueError, TypeError):
                    pass
        return data

    @model_validator(mode="after")
    def validate_segment_requirements(self) -> "ApplicantProfileBase":
        if self.applicant_segment == ApplicantSegment.GIG_WORKER and not self.gig_work_type:
            raise ValueError("gig_work_type is required for GIG_WORKER profiles.")
        return self


class ApplicantProfileCreate(ApplicantProfileBase):
    """Schema for creating an applicant profile."""

    user_id: Optional[UUID] = Field(
        None,
        description="Associated User account primary key UUID",
    )


class ApplicantProfileUpdate(BaseModel):
    """Schema for updating an applicant profile."""

    applicant_segment: Optional[ApplicantSegment] = None
    gig_work_type: Optional[str] = Field(None, min_length=2, max_length=100)
    years_working: Optional[Decimal] = Field(None, ge=0, le=50)
    average_working_days: Optional[int] = Field(None, ge=0, le=31)
    business_or_loan_purpose: Optional[str] = Field(None, max_length=255)

    @model_validator(mode="before")
    @classmethod
    def map_incoming_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if not data.get("gig_work_type") and data.get("work_type"):
                data["gig_work_type"] = str(data["work_type"])
            if data.get("years_working") is None and data.get("experience_months") is not None:
                try:
                    exp = float(data["experience_months"])
                    data["years_working"] = Decimal(str(round(exp / 12.0, 1)))
                except (ValueError, TypeError):
                    pass
            if not data.get("business_or_loan_purpose") and data.get("preferred_loan_purpose"):
                data["business_or_loan_purpose"] = str(data["preferred_loan_purpose"])[:255]
            if data.get("average_working_days") is None and data.get("average_working_days_per_week") is not None:
                try:
                    days = float(data["average_working_days_per_week"])
                    data["average_working_days"] = min(31, max(0, int(round(days * 4.33))))
                except (ValueError, TypeError):
                    pass
        return data


class ApplicantProfileResponse(BaseModel):
    """Response schema for applicant profile."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    applicant_segment: ApplicantSegment = ApplicantSegment.GIG_WORKER
    gig_work_type: Optional[str] = None
    years_working: Optional[Decimal] = None
    average_working_days: Optional[int] = None
    business_or_loan_purpose: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="before")
    @classmethod
    def default_missing_segment(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if data.get("applicant_segment") is None:
                data["applicant_segment"] = ApplicantSegment.GIG_WORKER
        elif hasattr(data, "applicant_segment") and getattr(data, "applicant_segment") is None:
            return {
                "id": getattr(data, "id"),
                "user_id": getattr(data, "user_id"),
                "applicant_segment": ApplicantSegment.GIG_WORKER,
                "gig_work_type": getattr(data, "gig_work_type", None),
                "years_working": getattr(data, "years_working", None),
                "average_working_days": getattr(data, "average_working_days", None),
                "business_or_loan_purpose": getattr(data, "business_or_loan_purpose", None),
                "created_at": getattr(data, "created_at"),
                "updated_at": getattr(data, "updated_at"),
            }
        return data

    @computed_field
    @property
    def work_type(self) -> str:
        if self.gig_work_type:
            return self.gig_work_type
        return "STUDENT" if self.applicant_segment == ApplicantSegment.STUDENT else ""

