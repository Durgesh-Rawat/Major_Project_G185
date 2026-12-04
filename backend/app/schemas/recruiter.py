from __future__ import annotations

from pydantic import Field

from .application import ApplicantOut
from .candidate import CandidateProfileOut, ResumeOut
from .common import CamelModel
from .screening import ScreeningResultOut


class CompanyOut(CamelModel):
    id: str
    name: str
    logo_url: str | None = None
    description: str
    website: str | None = None
    location: str | None = None
    industry: str | None = None
    size: str | None = None


class CompanyUpdate(CamelModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    website: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=160)
    industry: str | None = Field(default=None, max_length=120)
    size: str | None = Field(default=None, max_length=60)
    id: str | None = None
    logo_url: str | None = None


class TimePointOut(CamelModel):
    label: str
    value: int


class JobPerformanceOut(CamelModel):
    job_id: str
    title: str
    applicants: int
    shortlisted: int


class RecruiterTotals(CamelModel):
    active_jobs: int
    applicants: int
    shortlisted: int
    rejected: int


class ScreeningActivityOut(CamelModel):
    screened: int
    pending: int
    not_screened: int


class RecruiterDashboardOut(CamelModel):
    totals: RecruiterTotals
    recent_applications: list[ApplicantOut]
    job_performance: list[JobPerformanceOut]
    applications_trend: list[TimePointOut]
    screening_activity: ScreeningActivityOut


class CandidateDetailsOut(CamelModel):
    applicant: ApplicantOut
    profile: CandidateProfileOut
    resume: ResumeOut | None = None
    screening: ScreeningResultOut | None = None
