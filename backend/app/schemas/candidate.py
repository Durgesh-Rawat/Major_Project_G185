from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from .common import CamelModel
from .job import JobOut


class EducationIn(CamelModel):
    id: str = Field(max_length=64)
    degree: str = Field(max_length=160)
    institution: str = Field(max_length=200)
    field_of_study: str | None = Field(default=None, max_length=160)
    graduation_year: int = Field(ge=1950, le=2100)
    grade: str | None = Field(default=None, max_length=40)


class WorkExperienceIn(CamelModel):
    id: str = Field(max_length=64)
    title: str = Field(max_length=160)
    company: str = Field(max_length=160)
    location: str | None = Field(default=None, max_length=160)
    start_date: str = Field(max_length=20)
    end_date: str | None = Field(default=None, max_length=20)
    current: bool | None = None
    description: str | None = Field(default=None, max_length=4000)


class ProjectIn(CamelModel):
    id: str = Field(max_length=64)
    name: str = Field(max_length=160)
    description: str = Field(max_length=4000)
    tech_stack: list[str] = Field(default_factory=list, max_length=40)
    url: str | None = Field(default=None, max_length=300)


class CertificationIn(CamelModel):
    id: str = Field(max_length=64)
    name: str = Field(max_length=200)
    issuer: str = Field(max_length=160)
    year: int = Field(ge=1950, le=2100)
    url: str | None = Field(default=None, max_length=300)


class CandidateProfileOut(CamelModel):
    id: str
    full_name: str
    email: str
    phone: str | None = None
    location: str | None = None
    avatar_url: str | None = None
    headline: str | None = None
    summary: str | None = None
    college: str | None = None
    degree: str | None = None
    graduation_year: int | None = None
    education: list[EducationIn] = []
    skills: list[str] = []
    experience: list[WorkExperienceIn] = []
    projects: list[ProjectIn] = []
    certifications: list[CertificationIn] = []
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None


class CandidateProfileUpdate(CamelModel):
    """Partial update: only the fields present in the request body are changed."""

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=40)
    location: str | None = Field(default=None, max_length=160)
    headline: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=4000)
    college: str | None = Field(default=None, max_length=200)
    degree: str | None = Field(default=None, max_length=120)
    graduation_year: int | None = Field(default=None, ge=1950, le=2100)
    education: list[EducationIn] | None = Field(default=None, max_length=20)
    skills: list[str] | None = Field(default=None, max_length=100)
    experience: list[WorkExperienceIn] | None = Field(default=None, max_length=30)
    projects: list[ProjectIn] | None = Field(default=None, max_length=30)
    certifications: list[CertificationIn] | None = Field(default=None, max_length=30)
    linkedin_url: str | None = Field(default=None, max_length=300)
    github_url: str | None = Field(default=None, max_length=300)
    portfolio_url: str | None = Field(default=None, max_length=300)
    # accepted but ignored (server-controlled / read-only in the UI payloads)
    id: str | None = None
    email: str | None = None
    avatar_url: str | None = None


class ResumeOut(CamelModel):
    id: str
    file_name: str
    file_size: int
    mime_type: str
    uploaded_at: datetime
    download_url: str | None = None
    parse_status: Literal["UPLOADED", "PARSING", "PARSED", "FAILED"]


class UrlOut(CamelModel):
    url: str


class BookmarkIn(CamelModel):
    job_id: str
