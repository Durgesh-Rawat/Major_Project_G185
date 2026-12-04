from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from .common import CamelModel

ApplicationStatus = Literal["APPLIED", "UNDER_REVIEW", "SHORTLISTED", "INTERVIEW", "SELECTED", "REJECTED"]
ResumeStatus = Literal["MISSING", "UPLOADED", "PARSING", "PARSED", "FAILED"]
ScreeningStatus = Literal["NOT_SCREENED", "PENDING", "COMPLETED", "FAILED"]


class ApplicationEventOut(CamelModel):
    status: ApplicationStatus
    at: datetime
    note: str | None = None


class ApplicationOut(CamelModel):
    id: str
    job_id: str
    job_title: str
    company_name: str
    location: str
    applied_at: datetime
    status: ApplicationStatus
    history: list[ApplicationEventOut]


class ApplyIn(CamelModel):
    job_id: str = Field(min_length=1, max_length=20)


class StatusUpdateIn(CamelModel):
    status: ApplicationStatus
    note: str | None = Field(default=None, max_length=1000)


class ApplicantOut(CamelModel):
    application_id: str
    job_id: str
    job_title: str
    candidate_id: str
    candidate_name: str
    email: str | None = None
    avatar_url: str | None = None
    applied_at: datetime
    resume_status: ResumeStatus
    screening_status: ScreeningStatus
    ai_score: float | None = None
    status: ApplicationStatus
