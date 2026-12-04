"""Backend tests run against a REAL PostgreSQL database created from the Alembic migrations.

Default: postgresql+psycopg://postgres:password@localhost:5432/resume_portal_test (override with TEST_DATABASE_URL).
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TEST_DB = os.getenv("TEST_DATABASE_URL", "postgresql+psycopg://postgres:password@localhost:5432/resume_portal_test")
os.environ.update({
    "DATABASE_URL": TEST_DB, "RATE_LIMIT_ENABLED": "false", "ENVIRONMENT": "test", "SECRET_KEY": "test-secret-key-for-pytest-only-0123456789",
    "UPLOAD_DIR": tempfile.mkdtemp(prefix="rs_uploads_"), "CORS_ORIGINS": "http://localhost:3000",
    "AI_MODEL_PATH": "/nonexistent/offline-model", "AI_ALLOW_FALLBACK": "true",
})
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "ai-engine" / "tests"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from make_fixtures import BACKEND_RESUME, FRONTEND_RESUME, build_all  # noqa: E402,F401


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    from sqlalchemy import create_engine

    eng = create_engine(TEST_DB, isolation_level="AUTOCOMMIT")
    with eng.connect() as c:
        c.execute(text("DROP SCHEMA public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    eng.dispose()
    out = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    yield


@pytest.fixture(autouse=True)
def clean_db(migrated_db):
    from app.database.session import get_engine

    with get_engine().begin() as c:
        c.execute(text("TRUNCATE users, companies, contact_messages RESTART IDENTITY CASCADE"))
    for sub in ("resumes", "media"):
        for f in (Path(os.environ["UPLOAD_DIR"]) / sub).glob("*"):
            f.unlink()
    yield


@pytest.fixture(scope="session")
def app():
    from app.main import create_app

    return create_app()


@pytest.fixture
def make_client(app):
    clients = []

    def _make() -> TestClient:
        c = TestClient(app, base_url="http://localhost:8000", raise_server_exceptions=True)
        clients.append(c)
        return c

    yield _make
    for c in clients:
        c.close()


@pytest.fixture(scope="session")
def resume_files(tmp_path_factory):
    return build_all(tmp_path_factory.mktemp("resumes"))


def register(client, role, email, name="Test User", password="Passw0rd!x", company=None):
    body = {"name": name, "email": email, "password": password, "role": role}
    if company:
        body["companyName"] = company
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201, r.text
    return r.json()["user"]


@pytest.fixture
def candidate(make_client):
    c = make_client()
    c.user = register(c, "CANDIDATE", "cand@example.com", "Aarav Sharma")
    return c


@pytest.fixture
def recruiter(make_client):
    c = make_client()
    c.user = register(c, "RECRUITER", "rec@example.com", "Rhea Recruiter", company="Acme Tech")
    return c


@pytest.fixture
def admin(make_client):
    from app.core.security import hash_password
    from app.database.session import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        db.add(User(full_name="Admin", email="admin@example.com", hashed_password=hash_password("Adm1nPassw0rd"), role="ADMIN"))
        db.commit()
    c = make_client()
    r = c.post("/api/auth/login", json={"email": "admin@example.com", "password": "Adm1nPassw0rd"})
    assert r.status_code == 200
    return c


JOB_BODY = {
    "title": "Backend Engineer", "description": "Build REST APIs and microservices with Python, FastAPI and PostgreSQL on Docker.",
    "requiredSkills": ["Python", "FastAPI", "PostgreSQL", "Docker"], "preferredSkills": ["Git"], "experienceLevel": "JUNIOR",
    "experienceRequired": "2-4 years", "educationRequirements": "B.Tech in Computer Science", "location": "Pune",
    "salaryMin": 600000, "salaryMax": 1200000, "employmentType": "FULL_TIME", "openings": 2, "deadline": "2099-12-31",
}


def upload_resume(client, path):
    with open(path, "rb") as fh:
        return client.post("/api/candidates/resume/upload", files={"file": (Path(path).name, fh, "application/octet-stream")})


@pytest.fixture
def job(recruiter):
    r = recruiter.post("/api/jobs", json=JOB_BODY)
    assert r.status_code == 201, r.text
    return r.json()
