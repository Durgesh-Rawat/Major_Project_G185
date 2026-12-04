from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field

from .application import ApplicationOut
from .auth import Role
from .candidate import ResumeOut
from .common import CamelModel
from .job import RecommendedJobOut
from .recruiter import TimePointOut

NotificationType = Literal["APPLICATION_UPDATE", "SHORTLISTED", "INTERVIEW", "NEW_APPLICANT", "SCREENING_COMPLETE", "SYSTEM"]


class NotificationOut(CamelModel):
    id: str
    type: NotificationType
    title: str
    message: str
    created_at: datetime
    is_read: bool
    href: str | None = None


class ContactIn(CamelModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    subject: str = Field(min_length=2, max_length=200)
    message: str = Field(min_length=5, max_length=5000)


class CandidateTotals(CamelModel):
    applications: int
    shortlisted: int
    rejected: int
    interviews: int


class CandidateDashboardOut(CamelModel):
    profile_completion: int
    resume: ResumeOut | None = None
    totals: CandidateTotals
    recommended_jobs: list[RecommendedJobOut]
    recent_activity: list[ApplicationOut]


class AdminUserOut(CamelModel):
    id: str
    name: str
    email: str
    role: Role
    is_active: bool
    created_at: datetime
    last_active_at: datetime | None = None


class AdminStatusIn(CamelModel):
    is_active: bool


class AdminTotals(CamelModel):
    users: int
    candidates: int
    recruiters: int
    jobs: int
    applications: int


class AdminActivityPoint(CamelModel):
    label: str
    users: int
    applications: int


class AdminDashboardOut(CamelModel):
    totals: AdminTotals
    activity: list[AdminActivityPoint]


class RegistrationPoint(CamelModel):
    label: str
    candidates: int
    recruiters: int


class StatusCount(CamelModel):
    status: str
    count: int


class AdminAnalyticsOut(CamelModel):
    registrations: list[RegistrationPoint]
    job_postings: list[TimePointOut]
    application_stats: list[StatusCount]
    screening_activity: list[TimePointOut]
