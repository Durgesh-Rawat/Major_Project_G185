from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from .mixins import TimestampMixin


class Job(TimestampMixin, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("employment_type in ('FULL_TIME','PART_TIME','INTERNSHIP','CONTRACT','REMOTE')", name="ck_jobs_employment_type"),
        CheckConstraint("experience_level in ('FRESHER','JUNIOR','MID','SENIOR')", name="ck_jobs_experience_level"),
        CheckConstraint("salary_min is null or salary_max is null or salary_min <= salary_max", name="ck_jobs_salary_range"),
        CheckConstraint("openings >= 1", name="ck_jobs_openings"),
        Index("ix_jobs_active_created", "is_active", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    recruiter_id: Mapped[int] = mapped_column(ForeignKey("recruiter_profiles.id", ondelete="CASCADE"), index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(Text)
    required_skills: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    preferred_skills: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    experience_level: Mapped[str] = mapped_column(String(20))
    experience_required: Mapped[str] = mapped_column(String(80), default="", server_default="")
    education_requirements: Mapped[str] = mapped_column(String(300), default="", server_default="")
    location: Mapped[str] = mapped_column(String(160), index=True)
    salary_min: Mapped[int | None] = mapped_column(Integer)
    salary_max: Mapped[int | None] = mapped_column(Integer)
    employment_type: Mapped[str] = mapped_column(String(20))
    openings: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    application_deadline: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # admin moderation
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    flag_reason: Mapped[str | None] = mapped_column(String(300))

    recruiter: Mapped["RecruiterProfile"] = relationship(back_populates="jobs")  # noqa: F821
    company: Mapped["Company"] = relationship(back_populates="jobs")  # noqa: F821
    applications: Mapped[list["Application"]] = relationship(back_populates="job", cascade="all, delete-orphan")  # noqa: F821
    screening_results: Mapped[list["ScreeningResult"]] = relationship(back_populates="job", cascade="all, delete-orphan")  # noqa: F821
