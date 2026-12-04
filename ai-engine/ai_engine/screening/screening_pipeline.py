"""End-to-end screening: resume file + job -> explainable ScreeningReport."""
from __future__ import annotations

import logging
from typing import Any

from ..config import EngineConfig
from ..embeddings.embedding_model import EmbeddingProvider, get_provider
from ..embeddings.similarity import aggregate_chunk_similarity
from ..models.schemas import JobSpec, ParsedResume, ScreeningReport, SkillEvidence
from ..preprocessing.text_cleaner import chunk_words, strip_identifying_info
from ..resume_parser.parser import parse_resume
from ..skill_extraction.skill_extractor import SkillExtractor, default_extractor
from ..skill_extraction.skill_taxonomy import Taxonomy
from . import score_calculator as sc
from .screening_report import build_strengths, build_summary, build_verification

log = logging.getLogger("ai_engine.screening")

_RESUME_SECTIONS_FOR_EMBEDDING = ("summary", "skills", "experience", "projects", "certifications", "education", "other")


def _extractor(config: EngineConfig) -> SkillExtractor:
    if config.skill_taxonomy_path:
        tax = Taxonomy()
        tax.load_file(config.skill_taxonomy_path)
        return SkillExtractor(tax)
    return default_extractor()


def job_text(job: JobSpec) -> str:
    """Job text used for embeddings (no personal data involved)."""
    bits = [f"Job title: {job.title}."]
    if job.required_skills:
        bits.append("Required skills: " + ", ".join(job.required_skills) + ".")
    if job.preferred_skills:
        bits.append("Preferred skills: " + ", ".join(job.preferred_skills) + ".")
    if job.education_requirements:
        bits.append(f"Education: {job.education_requirements}.")
    bits.append(job.description or "")
    return " ".join(bits)


def resume_chunks(parsed: ParsedResume) -> list[str]:
    """Chunks of resume content for embedding. The contact block (name, e-mail, phone, address) is excluded
    and any residual identifiers are stripped, so identity cannot influence similarity."""
    parts = [parsed.sections[k] for k in _RESUME_SECTIONS_FOR_EMBEDDING if k in parsed.sections]
    text = "\n".join(parts) if parts else parsed.text
    text = strip_identifying_info(text)
    return chunk_words(" ".join(text.split()))


def resolve_job_skills(job: JobSpec, extractor: SkillExtractor) -> tuple[list[str], list[str], bool]:
    """Normalised required / preferred skills; infers required skills from the description when none were given."""
    req = list(dict.fromkeys(extractor.normalize(s) for s in job.required_skills if s and s.strip()))
    pref = [s for s in dict.fromkeys(extractor.normalize(s) for s in job.preferred_skills if s and s.strip()) if s not in req]
    inferred = False
    if not req:
        text = f"{job.title}\n{job.description}"
        req = [s for s in extractor.extract_names(text) if s not in pref][:12]
        inferred = bool(req)
    return req, pref, inferred


def screen_parsed(
    parsed: ParsedResume,
    job: JobSpec,
    config: EngineConfig | None = None,
    provider: EmbeddingProvider | None = None,
    cosine: float | None = None,
    candidate_id: Any = None,
) -> ScreeningReport:
    """Score an already parsed resume against a job. `cosine` may be supplied when computed in batch."""
    config = config or EngineConfig.from_env()
    extractor = _extractor(config)
    provider = provider or get_provider(config.embedding)
    required, preferred, inferred = resolve_job_skills(job, extractor)

    # evidence for the job's skills (also covers custom skills outside the taxonomy)
    ev_list = extractor.extract(parsed.sections or {"text": parsed.text}, extra_terms=[*required, *preferred], scan_all_taxonomy=False)
    evidence: dict[str, SkillEvidence] = {e.name: e for e in ev_list}
    match = sc.match_skills(evidence, required, preferred, inferred)

    warnings = list(parsed.warnings)
    if inferred:
        warnings.append("The job lists no required skills; they were inferred from the job description.")
    if not required and not preferred:
        warnings.append("The job has no identifiable skills; skill matching was not scored.")

    skills = sc.skill_score(match, config.scoring)
    exp, exp_note, years = sc.experience_score(parsed, job, evidence, required)
    edu, edu_note, _ = sc.education_score(parsed, job)
    if exp_note:
        warnings.append(exp_note)

    # semantic similarity
    raw = cosine
    if raw is None:
        chunks = resume_chunks(parsed)
        if chunks and (job.description or job.title):
            raw = aggregate_chunk_similarity(provider.similarity_matrix(chunks, [job_text(job)])[:, 0])
    is_neural = provider.is_semantic
    sem = sc.semantic_score(raw, config.scoring, is_neural)
    backend_note = None
    if not is_neural:
        backend_note = "Semantic similarity used a keyword (TF-IDF) fallback because the embedding model was not available."
        warnings.append(backend_note + (f" ({provider.load_error})" if provider.load_error else ""))

    comps = {"skills": skills, "experience": exp, "education": edu, "semantic": sem}
    overall, used = sc.combine(comps, config.scoring)

    r = lambda v: None if v is None else round(v, 1)  # noqa: E731
    return ScreeningReport(
        overall_score=overall,
        skill_match_score=r(skills),
        experience_score=r(exp),
        education_score=r(edu),
        semantic_similarity=r(sem),
        matching_skills=match.matched_required,
        missing_skills=match.missing_required,
        preferred_skills_matched=match.matched_preferred,
        strengths=build_strengths(match, evidence, parsed, job, years, edu, sem, exp),
        areas_to_verify=build_verification(match, evidence, parsed, job, years, exp_note, edu_note, edu),
        screening_summary=build_summary(job, overall, comps, match, backend_note),
        extraction_warnings=list(dict.fromkeys(warnings)),
        analysis_status="COMPLETED" if overall is not None else "FAILED",
        embedding_backend=provider.backend,
        weights_used=used,
        raw_cosine=None if raw is None else round(float(raw), 4),
        candidate_id=candidate_id,
        job_id=job.job_id,
    )


def analyze_resume_against_job(resume_path: str, job_data: dict | JobSpec, config: EngineConfig | None = None,
                               candidate_id: Any = None) -> ScreeningReport:
    """Main entry point used by the backend. Raises ResumeParseError if the file cannot be read."""
    config = config or EngineConfig.from_env()
    job = job_data if isinstance(job_data, JobSpec) else JobSpec.from_dict(job_data)
    parsed = parse_resume(resume_path, _extractor(config))
    return screen_parsed(parsed, job, config, candidate_id=candidate_id)
