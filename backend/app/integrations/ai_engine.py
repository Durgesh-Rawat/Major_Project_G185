"""The ONLY place where the backend touches the AI engine (a plain Python package, no HTTP service).

Everything here is synchronous and independent of the request/response cycle, so it can run in background tasks.
"""
from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

from app.core.config import get_settings
from app.models import Job

log = logging.getLogger("app.ai")


class AIEngineUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def engine_config():
    try:
        from ai_engine import EmbeddingConfig, EngineConfig, ScoringConfig
    except ImportError as exc:  # pragma: no cover
        raise AIEngineUnavailable("The ai-engine package is not installed (pip install -e ../ai-engine).") from exc
    s = get_settings()
    return EngineConfig(
        scoring=ScoringConfig(w_skills=s.score_weight_skills, w_experience=s.score_weight_experience,
                              w_education=s.score_weight_education, w_semantic=s.score_weight_semantic),
        embedding=EmbeddingConfig(model_name=s.ai_model_name, model_path=s.ai_model_path, local_files_only=s.ai_local_files_only,
                                  allow_fallback=s.ai_allow_fallback, cache_folder=s.ai_model_cache),
        skill_taxonomy_path=s.skill_taxonomy_path,
    )


def job_to_spec(job: Job) -> dict[str, Any]:
    return {
        "id": str(job.id), "title": job.title, "description": job.description,
        "requiredSkills": list(job.required_skills or []), "preferredSkills": list(job.preferred_skills or []),
        "experienceLevel": job.experience_level, "experienceRequired": job.experience_required,
        "educationRequirements": job.education_requirements,
    }


def parse_resume_summary(path: str) -> dict[str, Any]:
    """Parse a stored resume and return the facts we keep in resumes.parsed_data. Raises ai_engine.ResumeParseError."""
    from ai_engine import parse_resume

    p = parse_resume(path)
    return {
        "sourceType": p.source_type, "pageCount": p.page_count, "characters": len(p.text),
        "sections": sorted(p.sections), "skills": p.skill_names, "education": p.education,
        "experienceMonths": p.experience_months, "projects": p.projects, "certifications": p.certifications, "warnings": p.warnings,
    }


def screen_resume(resume_path: str, job: Job, candidate_id: int) -> dict[str, Any]:
    """Run the full pipeline (parse -> skills -> embeddings -> scores) for one resume and one job."""
    from ai_engine import analyze_resume_against_job

    report = analyze_resume_against_job(resume_path, job_to_spec(job), engine_config(), candidate_id=candidate_id)
    return report.to_dict()


def recommend(profile: dict[str, Any], resume_path: str | None, jobs: list[Job], top_k: int = 10) -> list[dict[str, Any]]:
    from ai_engine import recommend_jobs

    recs = recommend_jobs({"profile": profile, "resume_path": resume_path}, [job_to_spec(j) for j in jobs], top_k=top_k, config=engine_config())
    return [r.to_dict() for r in recs]


def embedding_status() -> dict[str, Any]:
    """Diagnostics for /api/health/ai: which similarity backend is actually in use."""
    from ai_engine.embeddings.embedding_model import get_provider

    prov = get_provider(engine_config().embedding)
    return {"backend": prov.backend, "neural": prov.is_semantic, "loadError": prov.load_error}
