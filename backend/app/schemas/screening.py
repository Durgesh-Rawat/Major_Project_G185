from __future__ import annotations

from datetime import datetime
from typing import Literal

from .common import CamelModel


class ScreeningResultOut(CamelModel):
    application_id: str
    candidate_id: str
    candidate_name: str
    job_id: str
    overall_score: float
    skills_score: float | None = None
    experience_score: float | None = None
    education_score: float | None = None
    semantic_score: float | None = None
    matching_skills: list[str]
    missing_skills: list[str]
    preferred_skills_matched: list[str] = []
    strengths: list[str]
    verification_areas: list[str]
    extraction_warnings: list[str] = []
    summary: str | None = None
    embedding_backend: str | None = None
    weights_used: dict[str, float] | None = None
    generated_at: datetime


class AnalyzeOut(CamelModel):
    job_id: str
    run_id: str | None = None
    status: Literal["QUEUED", "RUNNING", "COMPLETED", "FAILED"]
    analyzed: int | None = None
    total: int | None = None
    processed: int | None = None
    failed: int | None = None
    message: str | None = None
