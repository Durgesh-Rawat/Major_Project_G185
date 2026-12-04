# Backend (FastAPI + PostgreSQL)

FastAPI · SQLAlchemy 2.0 · Pydantic v2 (camelCase on the wire) · Alembic · psycopg 3 · Argon2id · JWT in an httpOnly cookie · slowapi rate limiting.

```
app/
  main.py            app factory, CORS, Origin/CSRF check, static /media (avatars & logos only), health endpoints
  core/              config (env), security (argon2, JWT), deps (auth + role dependencies), errors, ratelimit
  database/          engine/session
  models/            SQLAlchemy tables      schemas/  Pydantic request/response models (camelCase)
  routers/           auth, candidates, jobs, applications, recruiter, screening, notifications, admin, public
  services/          serializers, files (secure uploads), notifications, screening_service (background runs)
  integrations/ai_engine.py   the ONLY bridge to the AI engine
alembic/             migrations (0001_initial_schema)      scripts/  create_admin, seed_demo, generate_docs
tests/               39 tests on a real PostgreSQL DB
```

## Run
See [../docs/SETUP_GUIDE.md](../docs/SETUP_GUIDE.md). Short version:
```bash
# run from inside backend/ (requirements.txt references ../ai-engine)
pip install -r requirements.txt && cp .env.example .env     # edit DATABASE_URL, SECRET_KEY
alembic upgrade head
uvicorn app.main:app --reload --port 8000                      # Swagger: http://localhost:8000/docs (disabled when ENVIRONMENT=production)
```

## Environment variables
See `.env.example` (all documented): `DATABASE_URL, SECRET_KEY, ACCESS_TOKEN_EXPIRE_MINUTES, COOKIE_NAME/SECURE/SAMESITE, CORS_ORIGINS, FRONTEND_URL, PUBLIC_BASE_URL, UPLOAD_DIR, MAX_RESUME_MB, MAX_IMAGE_MB, RATE_LIMIT_ENABLED, AI_*`, scoring weights.

## Migrations
```bash
alembic upgrade head                      # apply
alembic revision --autogenerate -m "msg"  # after changing models; review the file!
alembic check                             # fails if models and DB drift
```

## Tests
`pytest -q` (needs a `resume_portal_test` database; it is dropped and rebuilt from the real migrations). Covers registration/login/cookies,
CORS & Origin check, RBAC and ownership (recruiter A cannot touch recruiter B's jobs, applicants, resumes or screening), profiles, job CRUD/filter/sort/pagination,
resume validation & authorised download, duplicate applications, the full candidate→recruiter→AI→status→notification flow with real PDF/DOCX files,
failure/retry/duplicate-run handling, recommendations, notifications, admin APIs, image uploads.

## Security summary
Argon2id hashes · JWT cookie `HttpOnly; SameSite=Lax; Secure(in prod)` · role dependencies + ownership checks in every query (other users' data returns 404) ·
Origin check for CSRF · explicit-origin CORS · login timing-equalised, identical errors for unknown user / wrong password, generic forgot-password response ·
rate limits (login/register 10/min, forgot 5/min, contact 5/min) · uploads: extension + magic-byte + size checks, server-generated names, resumes never in a public path,
`Cache-Control: private, no-store` · validation errors never echo input · internal errors return a generic message · SQL only through SQLAlchemy.

## Known limitations
* JWTs are stateless: logout clears the cookie but a copied token works until expiry (use short expiry or add a token-version column if you need revocation).
* Rate limiting is per-process memory (slowapi); use Redis storage behind multiple workers.
* Background screening uses FastAPI `BackgroundTasks` (single process) – see AI_ARCHITECTURE §7.
* No e-mail sending: password-reset links are logged in development.
* The recommendation endpoint scores up to 150 newest open jobs per request (no caching).
