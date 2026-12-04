from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    environment: str = "development"
    database_url: str = "postgresql+psycopg://postgres:password@localhost:5432/resume_portal"
    secret_key: str = "dev-only-insecure-secret-change-me"
    access_token_expire_minutes: int = 720
    jwt_algorithm: str = "HS256"

    cookie_name: str = "rs_session"
    cookie_secure: bool = False
    cookie_samesite: str = "lax"

    cors_origins: str = "http://localhost:3000"
    frontend_url: str = "http://localhost:3000"

    upload_dir: str = "./uploads"
    max_resume_mb: int = 5
    max_image_mb: int = 2
    rate_limit_enabled: bool = True
    public_base_url: str = "http://localhost:8000"  # used to build absolute URLs for avatars / logos

    # AI engine (see ai-engine/README.md)
    ai_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    ai_model_path: str | None = None
    ai_local_files_only: bool = False
    ai_allow_fallback: bool = True
    ai_model_cache: str | None = None
    skill_taxonomy_path: str | None = None
    score_weight_skills: float = 0.40
    score_weight_experience: float = 0.25
    score_weight_education: float = 0.10
    score_weight_semantic: float = 0.25

    @field_validator("cookie_samesite")
    @classmethod
    def _samesite(cls, v: str) -> str:
        v = v.lower()
        if v not in {"lax", "strict", "none"}:
            raise ValueError("COOKIE_SAMESITE must be lax, strict or none")
        return v

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip() and o.strip() != "*"]

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        return p if p.is_absolute() else (BASE_DIR / p).resolve()

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.is_production and s.secret_key.startswith("dev-only"):
        raise RuntimeError("SECRET_KEY must be set in production")
    return s
