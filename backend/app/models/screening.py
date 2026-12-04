from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class ScreeningResult(Base):
    __tablename__ = "screening_results"
    __table_args__ = (
        UniqueConstraint("application_id", name="uq_screening_application"),
        CheckConstraint("screening_status in ('PENDING','COMPLETED','FAILED')", name="ck_screening_status"),
        Index("ix_screening_job_score", "job_id", "overall_score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidate_profiles.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    overall_score: Mapped[float | None] = mapped_column(Float)
    skill_match_score: Mapped[float | None] = mapped_column(Float)
    experience_score: Mapped[float | None] = mapped_column(Float)
    education_score: Mapped[float | None] = mapped_column(Float)
    semantic_similarity: Mapped[float | None] = mapped_column(Float)
    matching_skills: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    missing_skills: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    preferred_skills_matched: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    strengths: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    areas_to_verify: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    screening_summary: Mapped[str | None] = mapped_column(Text)
    extraction_warnings: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONB)  # weights used, embedding backend, raw cosine
    screening_status: Mapped[str] = mapped_column(String(20), default="PENDING", server_default="PENDING")
    error_message: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    job: Mapped["Job"] = relationship(back_populates="screening_results")  # noqa: F821
    application: Mapped["Application"] = relationship(back_populates="screening")  # noqa: F821


class ScreeningRun(Base):
    """One background screening batch for a job. At most one QUEUED/RUNNING run per job."""

    __tablename__ = "screening_runs"
    __table_args__ = (
        CheckConstraint("status in ('QUEUED','RUNNING','COMPLETED','FAILED')", name="ck_run_status"),
        Index("uq_screening_runs_one_active", "job_id", unique=True, postgresql_where=text("status in ('QUEUED','RUNNING')")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    requested_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), default="QUEUED", server_default="QUEUED")
    total: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    processed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    failed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
