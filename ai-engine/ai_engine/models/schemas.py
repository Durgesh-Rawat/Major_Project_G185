"""Plain dataclasses shared across the engine (no web-framework dependency)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class SkillEvidence:
    name: str                    # canonical skill name
    mentions: int = 0
    in_skills_section: bool = False
    in_context_section: bool = False   # found in experience / projects / certifications / summary
    snippets: list[str] = field(default_factory=list)

    @property
    def has_context(self) -> bool:
        return self.in_context_section


@dataclass
class ParsedResume:
    text: str = ""
    sections: dict[str, str] = field(default_factory=dict)
    skills: list[SkillEvidence] = field(default_factory=list)
    education: list[dict[str, Any]] = field(default_factory=list)   # {degree, level, field, year, raw}
    experience_months: int | None = None                           # None = could not be determined
    experience_entries: int = 0
    projects: list[str] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    page_count: int | None = None
    source_type: str | None = None

    @property
    def skill_names(self) -> list[str]:
        return [s.name for s in self.skills]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("text", None)
        d["charCount"] = len(self.text)
        return d


@dataclass
class JobSpec:
    """Job data the engine needs. Built by the integration layer from the database row."""

    title: str = ""
    description: str = ""
    required_skills: list[str] = field(default_factory=list)
    preferred_skills: list[str] = field(default_factory=list)
    experience_level: str | None = None        # FRESHER | JUNIOR | MID | SENIOR
    experience_required: str | None = None     # free text, e.g. "2-4 years"
    education_requirements: str | None = None  # free text, e.g. "B.Tech in Computer Science"
    job_id: Any = None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "JobSpec":
        return cls(
            title=d.get("title") or "",
            description=d.get("description") or "",
            required_skills=list(d.get("requiredSkills") or d.get("required_skills") or []),
            preferred_skills=list(d.get("preferredSkills") or d.get("preferred_skills") or []),
            experience_level=d.get("experienceLevel") or d.get("experience_level"),
            experience_required=d.get("experienceRequired") or d.get("experience_required"),
            education_requirements=d.get("educationRequirements") or d.get("education_requirements"),
            job_id=d.get("id") or d.get("job_id"),
        )


@dataclass
class ScreeningReport:
    overall_score: float | None
    skill_match_score: float | None
    experience_score: float | None
    education_score: float | None
    semantic_similarity: float | None
    matching_skills: list[str]
    missing_skills: list[str]
    preferred_skills_matched: list[str]
    strengths: list[str]
    areas_to_verify: list[str]
    screening_summary: str
    extraction_warnings: list[str]
    analysis_status: str = "COMPLETED"
    embedding_backend: str = "unknown"
    weights_used: dict[str, float] = field(default_factory=dict)
    raw_cosine: float | None = None
    candidate_id: Any = None
    job_id: Any = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class JobRecommendation:
    job_id: Any
    compatibility_score: float | None
    matching_skills: list[str]
    missing_skills: list[str]
    explanation: str
    embedding_backend: str = "unknown"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
