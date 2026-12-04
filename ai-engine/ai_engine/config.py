"""Configuration objects for the AI engine. Everything is overridable by the caller / environment."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class ScoringConfig:
    """Weights of the overall screening score (renormalised over the components that are available)."""

    w_skills: float = 0.40
    w_experience: float = 0.25
    w_education: float = 0.10
    w_semantic: float = 0.25

    # Skill component: required skills dominate, preferred skills add a smaller share.
    required_share: float = 0.80
    preferred_share: float = 0.20

    # Raw cosine similarity -> 0..100. MiniLM scores for resume/job pairs usually fall in ~0.15..0.65.
    semantic_floor: float = 0.15
    semantic_ceiling: float = 0.65
    # TF-IDF fallback cosines are systematically lower than neural ones, so it has its own calibration.
    fallback_floor: float = 0.03
    fallback_ceiling: float = 0.30

    @classmethod
    def from_env(cls) -> "ScoringConfig":
        def f(name: str, default: float) -> float:
            try:
                return float(os.getenv(name, default))
            except ValueError:
                return default

        return cls(
            w_skills=f("SCORE_WEIGHT_SKILLS", 0.40),
            w_experience=f("SCORE_WEIGHT_EXPERIENCE", 0.25),
            w_education=f("SCORE_WEIGHT_EDUCATION", 0.10),
            w_semantic=f("SCORE_WEIGHT_SEMANTIC", 0.25),
            semantic_floor=f("SEMANTIC_FLOOR", 0.15),
            semantic_ceiling=f("SEMANTIC_CEILING", 0.65),
        )

    def weights(self) -> dict[str, float]:
        return {
            "skills": self.w_skills,
            "experience": self.w_experience,
            "education": self.w_education,
            "semantic": self.w_semantic,
        }


@dataclass
class EmbeddingConfig:
    """How the semantic model is loaded.

    model_name: HuggingFace id (downloaded on first use) – default all-MiniLM-L6-v2.
    model_path: optional local folder; if set it is used instead of the hub (works offline).
    local_files_only: never touch the network (use together with a pre-downloaded model).
    allow_fallback: if the model cannot be loaded, use a TF-IDF similarity and *flag it* in the report.
    """

    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    model_path: str | None = None
    local_files_only: bool = False
    allow_fallback: bool = True
    cache_folder: str | None = None

    @classmethod
    def from_env(cls) -> "EmbeddingConfig":
        return cls(
            model_name=os.getenv("AI_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2"),
            model_path=os.getenv("AI_MODEL_PATH") or None,
            local_files_only=os.getenv("AI_LOCAL_FILES_ONLY", "false").lower() == "true",
            allow_fallback=os.getenv("AI_ALLOW_FALLBACK", "true").lower() == "true",
            cache_folder=os.getenv("AI_MODEL_CACHE") or None,
        )


@dataclass
class EngineConfig:
    scoring: ScoringConfig = field(default_factory=ScoringConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    skill_taxonomy_path: str | None = None  # optional JSON file that extends the built-in taxonomy

    @classmethod
    def from_env(cls) -> "EngineConfig":
        return cls(
            scoring=ScoringConfig.from_env(),
            embedding=EmbeddingConfig.from_env(),
            skill_taxonomy_path=os.getenv("SKILL_TAXONOMY_PATH") or None,
        )
