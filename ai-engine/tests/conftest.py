import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from ai_engine.config import EmbeddingConfig, EngineConfig  # noqa: E402
from make_fixtures import build_all  # noqa: E402


@pytest.fixture(scope="session")
def files(tmp_path_factory):
    return build_all(tmp_path_factory.mktemp("resumes"))


@pytest.fixture(scope="session")
def config():
    # Offline-safe: the model is unavailable in CI -> engine reports the TF-IDF fallback
    return EngineConfig(embedding=EmbeddingConfig(model_path="/nonexistent/model", allow_fallback=True))


BACKEND_JOB = {
    "id": "8", "title": "Backend Engineer",
    "description": "Build and maintain REST APIs and microservices using Python and FastAPI with PostgreSQL. Containerised deployments.",
    "requiredSkills": ["Python", "FastAPI", "PostgreSQL", "Docker"], "preferredSkills": ["Git", "Kubernetes"],
    "experienceLevel": "JUNIOR", "experienceRequired": "2-4 years", "educationRequirements": "B.Tech in Computer Science",
}
FRONTEND_JOB = {
    "id": "9", "title": "Frontend Developer",
    "description": "Create responsive interfaces with React, Next.js and TypeScript. Collaborate with designers.",
    "requiredSkills": ["React", "Next.js", "TypeScript"], "preferredSkills": ["Figma"],
    "experienceLevel": "MID", "experienceRequired": "3-5 years", "educationRequirements": "Bachelor's degree",
}
INTERN_JOB = {
    "id": "10", "title": "Software Engineering Intern",
    "description": "Entry-level role building web applications with JavaScript and React.",
    "requiredSkills": ["JavaScript", "React"], "preferredSkills": [],
    "experienceLevel": "FRESHER", "experienceRequired": "Fresher", "educationRequirements": "B.Tech / B.E. (Computer Science or IT)",
}


@pytest.fixture
def jobs():
    return {"backend": BACKEND_JOB, "frontend": FRONTEND_JOB, "intern": INTERN_JOB}
