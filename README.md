# AI-Powered Resume Screener & Job Portal

Final-year B.Tech CSE major project. A job portal that connects **candidates**, **recruiters** and **admins**, with a local,
explainable AI engine that parses resumes (PDF/DOCX), extracts skills, measures semantic similarity with Sentence Transformers and
produces a transparent compatibility report for every applicant.

## Features
* **Candidates** – register/login, profile (education, experience, projects, certifications, skills), resume upload with parse status,
  job search/filter/sort, bookmarks, apply, application timeline, notifications, AI job recommendations with explanations.
* **Recruiters** – company profile, job posting/editing/closing, applicants per job, **AI screening** (background run with live progress),
  score breakdown, matching/missing skills, strengths, "areas to verify", candidate comparison, shortlist/interview/select/reject, resume download.
* **Admins** – platform statistics, user activation/deactivation, job moderation (reported jobs), analytics.
* **AI engine** – real PDF/DOCX parsing, section/education/experience extraction, configurable skill taxonomy, MiniLM embeddings + cosine
  similarity, documented weighted score (skills 40 / experience 25 / education 10 / semantic 25), no fabricated numbers, no sensitive attributes.

## Stack
Next.js 16 / React 19 / TypeScript / Tailwind (existing frontend, preserved) · FastAPI · PostgreSQL 16 · SQLAlchemy 2 · Alembic · Pydantic v2 ·
JWT httpOnly cookies · Argon2id · PyMuPDF · python-docx · sentence-transformers · scikit-learn · pytest.

## Architecture
```
Browser (Next.js :3000) ──cookie + JSON(camelCase)──► FastAPI (:8000) ──► PostgreSQL
                                                         │  routers → services → models
                                                         └─► integrations/ai_engine.py ──► ai_engine (Python package)
                                                                                              parse → skills → embeddings → score → report
uploads/resumes (private, served only by authorised endpoints)
```
The AI engine is an in-process Python library (no separate HTTP service); screening runs as a background task and results are persisted in PostgreSQL.

## Repository
```
frontend/   existing Next.js app (design preserved; mock layer still available with NEXT_PUBLIC_USE_MOCK_DATA=true)
backend/    FastAPI app, Alembic migrations, scripts (create_admin, seed_demo, generate_docs), tests
ai-engine/  ai_engine package + tests
docs/       API_CONTRACT.md · DATABASE_SCHEMA.md · AI_ARCHITECTURE.md · SETUP_GUIDE.md
```

## Quick start
Full steps in [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md).
```bash
cd backend && python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt && pip install sentence-transformers
cp .env.example .env                                     # set DATABASE_URL + SECRET_KEY
alembic upgrade head && python -m scripts.seed_demo && uvicorn app.main:app --reload --port 8000
cd ../frontend && cp .env.example .env.local && npm install && npm run dev      # http://localhost:3000
```
Demo login (local only): recruiter `priya.nair@techcorp.example.com` / `Demo@12345`, candidate `aarav.sharma@demo.example.com` / `Demo@12345`,
admin `admin@demo.example.com` / `Admin@12345`.

## Demo workflow
Candidate applies → recruiter opens **AI Screening**, runs it, inspects scores/explanations, compares candidates, shortlists → candidate sees the new status and notification → admin reviews analytics.

## Verification summary
| Check | Result |
|---|---|
| AI engine tests (real PDF/DOCX, edge cases) | 31 passed |
| Backend tests on real PostgreSQL with Alembic migrations | 39 passed |
| Migration up/down/up + `alembic check` | clean |
| Live API responses vs. frontend TypeScript interfaces | all match |
| `tsc --noEmit`, ESLint, `next build` (mock mode off) | clean |
| Seeded data screened by the real engine | differentiated, explainable scores |

**Honest limits:** (1) the MiniLM model could not be downloaded in the build sandbox (no HuggingFace access), so automated runs used the flagged
TF-IDF fallback – run `python -m ai_engine.check_model` on your machine to verify the neural path; (2) no browser-driven UI test was possible in the
sandbox – API behaviour and contracts were verified, and the frontend was built, linted and served; (3) background screening is single-process (see docs/AI_ARCHITECTURE.md §7).
