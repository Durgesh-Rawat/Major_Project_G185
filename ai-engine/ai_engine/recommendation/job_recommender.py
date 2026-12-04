"""Rank jobs for a candidate with the same scoring engine used for screening."""
from __future__ import annotations

from datetime import date
from typing import Any

from ..config import EngineConfig
from ..embeddings.embedding_model import get_provider
from ..embeddings.similarity import aggregate_chunk_similarity
from ..models.schemas import JobRecommendation, JobSpec, ParsedResume
from ..resume_parser.parser import parse_resume, parse_text
from ..screening.screening_pipeline import _extractor, job_text, resume_chunks, screen_parsed


def _month_index(value: str | None, today: date) -> int | None:
    if not value:
        return None
    try:
        parts = str(value)[:10].split("-")
        return int(parts[0]) * 12 + (int(parts[1]) if len(parts) > 1 else 1)
    except (ValueError, IndexError):
        return None


def profile_to_text(profile: dict[str, Any]) -> str:
    """Render a candidate profile (frontend CandidateProfile shape, camelCase or snake_case) as resume-like text."""
    g = lambda d, *keys: next((d.get(k) for k in keys if d.get(k)), None)  # noqa: E731
    lines: list[str] = []
    if g(profile, "summary"):
        lines += ["SUMMARY", g(profile, "summary")]
    if profile.get("skills"):
        lines += ["SKILLS", ", ".join(profile["skills"])]
    exp = profile.get("experience") or []
    if exp:
        lines.append("EXPERIENCE")
        for e in exp:
            lines.append(f"{e.get('title', '')} at {e.get('company', '')}")
            if e.get("description"):
                lines.append(e["description"])
    projects = profile.get("projects") or []
    if projects:
        lines.append("PROJECTS")
        for p in projects:
            lines.append(p.get("name", ""))
            lines.append(f"{p.get('description', '')} Tech: {', '.join(p.get('techStack') or p.get('tech_stack') or [])}")
    certs = profile.get("certifications") or []
    if certs:
        lines.append("CERTIFICATIONS")
        lines += [f"{c.get('name', '')} {c.get('issuer', '')}" for c in certs]
    edu = profile.get("education") or []
    if edu:
        lines.append("EDUCATION")
        for e in edu:
            lines.append(f"{e.get('degree', '')} in {e.get('fieldOfStudy') or e.get('field_of_study') or ''} {e.get('graduationYear') or e.get('graduation_year') or ''}")
    elif g(profile, "degree"):
        lines += ["EDUCATION", f"{profile.get('degree')} {profile.get('graduationYear') or profile.get('graduation_year') or ''}"]
    return "\n".join(lines)


def parsed_from_profile(profile: dict[str, Any], extractor=None) -> ParsedResume:
    parsed = parse_text(profile_to_text(profile), extractor, source_type="profile")
    # experience duration from structured dates (more reliable than text parsing)
    today = date.today()
    spans = []
    for e in profile.get("experience") or []:
        s = _month_index(e.get("startDate") or e.get("start_date"), today)
        end_raw = e.get("endDate") or e.get("end_date")
        en = today.year * 12 + today.month if (e.get("current") or not end_raw) else _month_index(end_raw, today)
        if s and en and en >= s:
            spans.append((s, en + 1))
    if spans:
        spans.sort()
        merged = [list(spans[0])]
        for a, b in spans[1:]:
            if a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        parsed.experience_months = sum(b - a for a, b in merged)
        parsed.experience_entries = len(spans)
    parsed.projects = [p.get("name", "") for p in (profile.get("projects") or []) if p.get("name")]
    parsed.warnings = [w for w in parsed.warnings if "section headings" not in w]
    return parsed


def recommend_jobs(candidate_data: dict[str, Any], available_jobs: list[dict | JobSpec], top_k: int = 10,
                   config: EngineConfig | None = None, min_score: float = 0.0) -> list[JobRecommendation]:
    """candidate_data: {"profile": {...}, "resume_path": "..."(optional)}.
    Skills from the profile and the parsed resume are combined; scoring uses the screening engine."""
    config = config or EngineConfig.from_env()
    extractor = _extractor(config)
    provider = get_provider(config.embedding)

    parsed = parsed_from_profile(candidate_data.get("profile") or {}, extractor)
    path = candidate_data.get("resume_path")
    if path:
        try:
            from_file = parse_resume(path, extractor)
            # the resume is the richer source; the profile fills in structured data it lacks
            if parsed.experience_months is None:
                parsed.experience_months = from_file.experience_months
            if not parsed.education:
                parsed.education = from_file.education
            parsed.projects = parsed.projects or from_file.projects
            parsed.sections = {k: "\n".join(x for x in (parsed.sections.get(k), from_file.sections.get(k)) if x)
                               for k in set(parsed.sections) | set(from_file.sections)}
            parsed.text = parsed.text + "\n" + from_file.text
        except Exception:  # resume problems must not break recommendations
            parsed.warnings.append("The uploaded resume could not be read; recommendations use the profile only.")
    if not parsed.sections.get("skills") and not parsed.text.strip():
        return []

    specs = [j if isinstance(j, JobSpec) else JobSpec.from_dict(j) for j in available_jobs]
    if not specs:
        return []
    chunks = resume_chunks(parsed)
    cosines: list[float | None]
    if chunks:
        mat = provider.similarity_matrix(chunks, [job_text(j) for j in specs])
        cosines = [aggregate_chunk_similarity(mat[:, i]) for i in range(len(specs))]
    else:
        cosines = [None] * len(specs)

    recs: list[JobRecommendation] = []
    for job, cos in zip(specs, cosines):
        rep = screen_parsed(parsed, job, config, provider, cosine=cos)
        if rep.overall_score is None or rep.overall_score < min_score:
            continue
        recs.append(JobRecommendation(
            job_id=job.job_id,
            compatibility_score=rep.overall_score,
            matching_skills=rep.matching_skills,
            missing_skills=rep.missing_skills,
            explanation=_explain(rep, job),
            embedding_backend=rep.embedding_backend,
        ))
    recs.sort(key=lambda r: (-(r.compatibility_score or 0), -len(r.matching_skills)))
    return recs[:top_k]


def _explain(rep, job: JobSpec) -> str:
    n_m, n_x = len(rep.matching_skills), len(rep.matching_skills) + len(rep.missing_skills)
    parts = []
    if n_x:
        parts.append(f"Your skills cover {n_m} of {n_x} required skills for this role")
        if rep.matching_skills:
            parts[-1] += f" ({', '.join(rep.matching_skills[:4])})"
        parts[-1] += "."
    if rep.missing_skills:
        parts.append(f"Skills to build: {', '.join(rep.missing_skills[:3])}.")
    if rep.semantic_similarity is not None:
        parts.append(f"Your profile content is {'closely' if rep.semantic_similarity >= 65 else 'partly'} aligned with the role description.")
    return " ".join(parts) or "Based on overlap between your profile and the job description."
