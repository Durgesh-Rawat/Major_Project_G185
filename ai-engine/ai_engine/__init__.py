"""AI engine: resume parsing, skill extraction, semantic matching, explainable screening and recommendations."""
from .config import EmbeddingConfig, EngineConfig, ScoringConfig
from .models.schemas import JobRecommendation, JobSpec, ParsedResume, ScreeningReport
from .recommendation.job_recommender import recommend_jobs
from .resume_parser.errors import ResumeParseError
from .resume_parser.parser import parse_resume, parse_text
from .screening.screening_pipeline import analyze_resume_against_job, screen_parsed

__all__ = [
    "EmbeddingConfig", "EngineConfig", "ScoringConfig", "JobRecommendation", "JobSpec", "ParsedResume", "ScreeningReport",
    "recommend_jobs", "ResumeParseError", "parse_resume", "parse_text", "analyze_resume_against_job", "screen_parsed",
]
__version__ = "1.0.0"
