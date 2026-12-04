"""Rule-based, explainable text for the screening report (no LLM)."""
from __future__ import annotations

from ..models.schemas import JobSpec, ParsedResume, SkillEvidence
from .score_calculator import SkillMatch, required_years


def _join(items: list[str], limit: int = 6) -> str:
    items = list(items)
    if len(items) > limit:
        return ", ".join(items[:limit]) + f" and {len(items) - limit} more"
    return ", ".join(items)


def build_strengths(m: SkillMatch, evidence: dict[str, SkillEvidence], parsed: ParsedResume, job: JobSpec, years: float | None,
                    edu: float | None, sem: float | None, exp: float | None) -> list[str]:
    out: list[str] = []
    if m.required and m.matched_required:
        out.append(f"Matches {len(m.matched_required)} of {len(m.required)} required skills ({_join(m.matched_required)}).")
    shown = [s for s in m.matched_required if evidence[s].has_context]
    if shown:
        out.append(f"Shows practical use of {_join(shown)} in experience or project descriptions.")
    if m.matched_preferred:
        out.append(f"Also covers preferred skills: {_join(m.matched_preferred)}.")
    min_y, _ = required_years(job)
    if years is not None and min_y > 0 and years >= min_y:
        out.append(f"About {years:.1f} years of dated experience identified (role asks for {min_y:g}+).")
    elif years and min_y == 0 and years > 0:
        out.append(f"About {years:.1f} years of dated experience or internships identified.")
    if min_y == 0 and len(parsed.projects) >= 2:
        out.append(f"Lists {len(parsed.projects)} projects, which supports practical experience for an entry-level role.")
    if edu is not None and edu >= 100:
        out.append("Education level meets the stated requirement.")
    if sem is not None and sem >= 70:
        out.append("Overall resume content is closely aligned with the role description.")
    return out


def build_verification(m: SkillMatch, evidence: dict[str, SkillEvidence], parsed: ParsedResume, job: JobSpec, years: float | None,
                       exp_note: str | None, edu_note: str | None, edu: float | None) -> list[str]:
    out: list[str] = []
    for s in m.missing_required[:8]:
        out.append(f"No mention of {s} found — confirm whether the candidate has experience with it.")
    structured = "skills" in parsed.sections and ("experience" in parsed.sections or "projects" in parsed.sections)
    if structured:
        listed_only = [s for s in m.matched_required if evidence[s].in_skills_section and not evidence[s].has_context]
        if listed_only:
            out.append(f"{_join(listed_only, 4)} appear only in the skills list, with no supporting project or experience — verify depth.")
    min_y, _ = required_years(job)
    if years is not None and min_y > 0 and years < min_y:
        out.append(f"About {years:.1f} years of dated experience identified, below the {min_y:g}+ years requested — verify any undated experience.")
    if exp_note:
        out.append(exp_note)
    if edu_note:
        out.append(edu_note)
    elif edu is not None and edu < 100:
        out.append("Education may not fully match the stated requirement — check the qualification details.")
    return out


def build_summary(job: JobSpec, overall: float | None, comps: dict[str, float | None], m: SkillMatch, backend_note: str | None) -> str:
    if overall is None:
        return "There was not enough extractable information to compute a compatibility score. Review the resume manually."
    label = "strong" if overall >= 75 else "moderate" if overall >= 50 else "limited"
    parts = [f"Screened against “{job.title or 'this role'}”: {label} compatibility ({overall:.0f}/100)."]
    if m.required:
        parts.append(f"{len(m.matched_required)} of {len(m.required)} required skills were found" + (" (required skills were inferred from the job description)." if m.required_inferred else "."))
    avail = [f"{name} {val:.0f}" for name, val in [("skills", comps.get("skills")), ("experience", comps.get("experience")), ("education", comps.get("education")), ("semantic", comps.get("semantic"))] if val is not None]
    if avail:
        parts.append("Components: " + ", ".join(avail) + ".")
    if backend_note:
        parts.append(backend_note)
    parts.append("This is a decision-support signal only; the hiring decision remains with the recruiter.")
    return " ".join(parts)
