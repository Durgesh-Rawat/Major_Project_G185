# Setup guide (fresh computer)

Tested on Ubuntu 24 with Python 3.12, Node 22, PostgreSQL 16. Windows/macOS work the same way (use `python -m venv`, activate with
`.venv\Scripts\activate` on Windows).

## 0. Prerequisites
* Python ≥ 3.11 · Node.js ≥ 20 · PostgreSQL ≥ 14 · Git. Internet access for the first install (and the first model download).

## 1. Database
```bash
# Linux:  sudo apt install postgresql        macOS: brew install postgresql@16        Windows: EnterpriseDB installer
sudo -u postgres psql -c "ALTER USER postgres PASSWORD 'password';"
sudo -u postgres psql -c "CREATE DATABASE resume_portal;"
```
(Use your own password and put it in `DATABASE_URL`.)

## 2. Backend + AI engine
```bash
cd AI-Resume-Screener/backend                          # IMPORTANT: run pip from inside backend/ (requirements.txt uses the relative path ../ai-engine)
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                       # also installs ai-engine (editable) – no torch yet
pip install sentence-transformers                     # real semantic model (pulls PyTorch, ~1–2 GB on Linux; use the CPU wheel index if short on disk)
cp .env.example .env                                  # Windows: copy .env.example .env  – then edit DATABASE_URL and SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste as SECRET_KEY
alembic upgrade head                                  # creates all tables
python -m ai_engine.check_model                       # downloads all-MiniLM-L6-v2 (~90 MB) on first run and verifies it
```
If you skip `sentence-transformers` the system still works but reports `tfidf-fallback` (keyword similarity) – see docs/AI_ARCHITECTURE.md.

## 3. Create an admin and (optionally) demo data
```bash
ADMIN_PASSWORD='ChooseAStrongOne1' python -m scripts.create_admin --email you@example.com --name "Your Name"
python -m scripts.seed_demo            # local demo accounts + real generated PDF/DOCX resumes (add --screen to run the AI now)
```
Demo logins (local only): admin `admin@demo.example.com` / `Admin@12345`; recruiters `priya.nair@techcorp.example.com`,
`rahul.mehta@dataworks.example.com`, `sara.khan@cloudnine.example.com`; candidates `aarav.sharma@`, `meera.iyer@`, `rohan.gupta@`,
`ananya.das@`, `vikram.singh@`, `neha.verma@demo.example.com` — password `Demo@12345`.

## 4. Run
```bash
# terminal 1 – API (http://localhost:8000, Swagger at /docs)
cd backend && uvicorn app.main:app --reload --port 8000
# terminal 2 – frontend (http://localhost:3000)
cd frontend && cp .env.example .env.local && npm install && npm run dev
```
Check: `curl localhost:8000/api/health` → `{"status":"ok"}`, `curl localhost:8000/api/health/ai` → shows the active similarity backend.

## 5. Try the workflow
1. Log in as `aarav.sharma@demo.example.com` → Resume page shows a parsed resume → Jobs → apply.
2. Log in as `priya.nair@techcorp.example.com` → *AI Screening* → pick a job → **Run AI screening** → watch progress → open a result.
3. Shortlist the candidate from the candidate page; log back in as the candidate to see the status and notification.
4. Log in as the admin for users, jobs (including the reported one) and analytics.

Password-reset links are printed in the **API log** (no mail server is configured).

## 6. Tests
```bash
cd ai-engine && pytest -q                                   # 31 tests, no database/model needed
sudo -u postgres psql -c "CREATE DATABASE resume_portal_test;"
cd ../backend && pytest -q                                   # 39 tests, real PostgreSQL via the Alembic migrations
cd ../frontend && npx tsc --noEmit && npm run lint && npm run build
```
Backend tests use `TEST_DATABASE_URL` (default `postgresql+psycopg://postgres:password@localhost:5432/resume_portal_test`) and wipe that DB.

## 7. Production notes
`ENVIRONMENT=production`, HTTPS, `COOKIE_SECURE=true`, strong `SECRET_KEY`, exact `CORS_ORIGINS`, `PUBLIC_BASE_URL`, a mail sender for
password reset, a real job queue (see AI_ARCHITECTURE §7), backups of the `uploads/` folder, `next.config.ts` `images.remotePatterns` for the API host if you switch to `next/image`.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Login works but you are logged out on reload | Frontend and API must be on the same *site* (e.g. both `localhost`); check `CORS_ORIGINS` equals the exact frontend origin |
| `Connection refused` on tests/API | PostgreSQL is not running (`sudo service postgresql start`) |
| Screening says "keyword (TF-IDF) fallback" | Install `sentence-transformers`, run `python -m ai_engine.check_model`, or set `AI_MODEL_PATH` for offline use |
| `403 Cross-origin request blocked` | Add the frontend origin to `CORS_ORIGINS` |
