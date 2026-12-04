"""Transparent score components (each 0..100 or None when the information is not available).

overall = sum(w_i * s_i) / sum(w_i)   over the components that are available (weights are renormalised).
Missing information never counts as a zero – the component is dropped and the report says so.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..config import ScoringConfig
from ..embeddings.similarity import calibrate
from ..models.schemas import JobSpec, ParsedResume, SkillEvidence
from ..resume_parser.section_extractor import _DEGREES, FIELD_KEYWORDS

LEVEL_YEARS = {"FRESHER": (0.0, 1.0), "JUNIOR": (1.0, 3.0), "MID": (3.0, 6.0), "SENIOR": (6.0, None)}

_CS_GROUP = {"computer science", "information technology", "software engineering", "computer applications", "data science",
             "artificial intelligence", "machine learning", "information systems", "cyber security"}


# ------------------------------------------------------------------ skills
@dataclass
class SkillMatch:
    required: list[str]
    preferred: list[str]
    matched_required: list[str]
    missing_required: list[str]
    matched_preferred: list[str]
    required_inferred: bool = False


def match_skills(evidence: dict[str, SkillEvidence], required: list[str], preferred: list[str], inferred: bool = False) -> SkillMatch:
    mr = [s for s in required if s in evidence]
    mp = [s for s in preferred if s in evidence]
    return SkillMatch(required, preferred, mr, [s for s in required if s not in evidence], mp, inferred)


def skill_score(m: SkillMatch, cfg: ScoringConfig) -> float | None:
    """required coverage (default 80%) + preferred coverage (20%). Only-required / only-preferred jobs use what exists."""
    req = len(m.matched_required) / len(m.required) if m.required else None
    pref = len(m.matched_preferred) / len(m.preferred) if m.preferred else None
    if req is None and pref is None:
        return None
    if req is None:
        return 100.0 * pref
    if pref is None:
        return 100.0 * req
    total = cfg.required_share + cfg.preferred_share
    return 100.0 * (cfg.required_share * req + cfg.preferred_share * pref) / total


# -------------------------------------------------------------- experience
def required_years(job: JobSpec) -> tuple[float, float | None]:
    """(min_years, max_years) from the free-text requirement, falling back to the experience level."""
    txt = (job.experience_required or "").lower()
    if txt:
        if re.search(r"\b(fresher|entry[- ]level|no experience|freshers)\b", txt):
            return 0.0, 1.0
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)", txt)
        if m:
            return float(m.group(1)), float(m.group(2))
        m = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", txt)
        if m:
            return float(m.group(1)), None
    return LEVEL_YEARS.get((job.experience_level or "").upper(), (0.0, None))


def experience_score(parsed: ParsedResume, job: JobSpec, req_evidence: dict[str, SkillEvidence], required: list[str]) -> tuple[float | None, str | None, float | None]:
    """Returns (score|None, note|None, years|None)."""
    min_y, _max_y = required_years(job)
    years = parsed.experience_months / 12.0 if parsed.experience_months is not None else None
    ctx = None
    if required:
        ctx = 100.0 * sum(1 for s in required if s in req_evidence and req_evidence[s].has_context) / len(required)

    if min_y > 0:
        if years is None:
            return None, "Work experience duration could not be determined; experience was not scored.", None
        y_score = min(100.0, 100.0 * years / min_y)
        score = 0.7 * y_score + 0.3 * ctx if ctx is not None else y_score
        return score, None, years

    # entry-level role: look for practical activity and for required skills shown in context
    n_proj = len(parsed.projects)
    if (years or 0) > 0 or n_proj >= 2:
        activity = 100.0
    elif n_proj == 1:
        activity = 70.0
    elif "projects" in parsed.sections or "experience" in parsed.sections:
        activity = 40.0
    else:
        if ctx is None:
            return None, "No experience or project information found; experience was not scored.", years
        return ctx, None, years
    score = 0.5 * activity + 0.5 * ctx if ctx is not None else activity
    return score, None, years


# --------------------------------------------------------------- education
def _levels_in(text: str) -> list[int]:
    low = text.lower()
    found = [lvl for pat, lvl, _ in _DEGREES if lvl >= 1 and re.search(pat, low)]
    if not found and re.search(r"\b(graduate|graduation|bachelor|degree|undergraduate)\b", low):
        found = [2]
    return found


def education_score(parsed: ParsedResume, job: JobSpec) -> tuple[float | None, str | None, str | None]:
    """Returns (score|None, note|None, requirement_summary|None)."""
    req_text = job.education_requirements or ""
    req_levels = _levels_in(req_text)
    if not req_levels:
        return None, None, None  # nothing required -> not scored (not a penalty, not a bonus)
    req_level = min(req_levels)
    req_fields = [f for f in FIELD_KEYWORDS if f in req_text.lower()]
    if not req_fields and re.search(r"\b(computer|software|it)\b", req_text.lower()):
        req_fields = ["computer science"]

    degrees = [e for e in parsed.education if e["level"] >= 1] or parsed.education
    if not degrees:
        return None, "Education could not be extracted from the resume; education was not scored.", req_text[:80]
    best = max(e["level"] for e in degrees)
    if best >= req_level:
        base = 100.0
    elif best == req_level - 1:
        base = 60.0
    else:
        base = 30.0
    if req_fields:
        res_fields = {f for e in degrees for f in e.get("fields", [])}
        if res_fields:
            wanted_cs = any(f in _CS_GROUP for f in req_fields)
            ok = bool(res_fields & set(req_fields)) or (wanted_cs and bool(res_fields & _CS_GROUP))
            if not ok:
                base *= 0.8
    return base, None, req_text[:80]


# ---------------------------------------------------------------- semantic
def semantic_score(cosine: float | None, cfg: ScoringConfig, is_neural: bool) -> float | None:
    if cosine is None:
        return None
    floor, ceil = (cfg.semantic_floor, cfg.semantic_ceiling) if is_neural else (cfg.fallback_floor, cfg.fallback_ceiling)
    return calibrate(cosine, floor, ceil)


# ------------------------------------------------------------------ overall
def combine(components: dict[str, float | None], cfg: ScoringConfig) -> tuple[float | None, dict[str, float]]:
    """Weighted mean over available components. Returns (overall|None, normalised weights actually used)."""
    weights = cfg.weights()
    avail = {k: v for k, v in components.items() if v is not None and weights.get(k, 0) > 0}
    total_w = sum(weights[k] for k in avail)
    if not avail or total_w <= 0:
        return None, {}
    used = {k: round(weights[k] / total_w, 4) for k in avail}
    overall = sum(components[k] * weights[k] for k in avail) / total_w
    return round(overall, 1), used
