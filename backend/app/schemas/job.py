from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from .common import CamelModel

EmploymentType = Literal["FULL_TIME", "PART_TIME", "INTERNSHIP", "CONTRACT", "REMOTE"]
ExperienceLevel = Literal["FRESHER", "JUNIOR", "MID", "SENIOR"]


class JobOut(CamelModel):
    id: str
    title: str
    company_id: str
    company_name: str
    company_logo_url: str | None = None
    location: str
    employment_type: EmploymentType
    experience_level: ExperienceLevel
    experience_required: str
    education_requirements: str
    description: str
    required_skills: list[str]
    preferred_skills: list[str]
    salary_min: int | None = None
    salary_max: int | None = None
    openings: int
    deadline: str
    posted_at: datetime
    is_active: bool
    applicants_count: int | None = None
    is_flagged: bool | None = None
    flag_reason: str | None = None


class RecommendedJobOut(JobOut):
    match_score: float | None = None
    match_explanation: str | None = None
    matching_skills: list[str] = []
    missing_skills: list[str] = []


def _clean_skills(v: list[str]) -> list[str]:
    out: list[str] = []
    for s in v:
        s = " ".join(s.split())
        if s and len(s) <= 60 and s.lower() not in {x.lower() for x in out}:
            out.append(s)
    return out


class JobFormIn(CamelModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=20, max_length=20000)
    required_skills: list[str] = Field(default_factory=list, max_length=40)
    preferred_skills: list[str] = Field(default_factory=list, max_length=40)
    experience_level: ExperienceLevel
    experience_required: str = Field(default="", max_length=80)
    education_requirements: str = Field(default="", max_length=300)
    location: str = Field(min_length=2, max_length=160)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    employment_type: EmploymentType
    openings: int = Field(default=1, ge=1, le=10000)
    deadline: date

    _skills = field_validator("required_skills", "preferred_skills")(_clean_skills)

    @field_validator("deadline", mode="before")
    @classmethod
    def _deadline_date(cls, v):
        """The frontend sends an ISO timestamp; only the calendar date is stored."""
        if isinstance(v, str) and len(v) > 10 and v[10] in "T ":
            from datetime import datetime

            try:
                return datetime.fromisoformat(v.replace("Z", "+00:00")).date()
            except ValueError:
                return v[:10]
        return v

    
    @model_validator(mode="after")
    def _salary(self):
        if self.salary_min is not None and self.salary_max is not None and self.salary_min > self.salary_max:
            raise ValueError("salaryMin cannot exceed salaryMax")
        return self


class JobActiveIn(CamelModel):
    is_active: bool


class ReportIn(CamelModel):
    reason: str = Field(min_length=3, max_length=300)


class ModerationIn(CamelModel):
    action: Literal["dismiss"]
