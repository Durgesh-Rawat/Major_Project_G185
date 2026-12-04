# AI architecture

The AI engine (`ai-engine/ai_engine`) is a plain Python package. It knows nothing about HTTP or the database; the backend
calls it through one module, `backend/app/integrations/ai_engine.py`. **No external LLM or paid API is used or required.**

```
resume file (PDF/DOCX) ─► resume_parser ─► ParsedResume ─┐
                          (text, sections, skills,       │
                           education, experience,        ├─► screening_pipeline ─► ScreeningReport
job (title, description, skills, ...) ─► JobSpec ────────┘      │   skill / experience / education / semantic
                                                               │   + strengths, areas_to_verify, summary, warnings
candidate profile ─► parsed_from_profile ─► recommend_jobs ────┘   (same scoring engine, ranked per job)
```

## 1. Parsing (`resume_parser/`, `preprocessing/`)

1. **Text extraction** – PyMuPDF for PDF (magic-byte check, password / scanned-PDF detection), python-docx for DOCX (paragraphs
   **and table cells, in document order**). Corrupt, empty, encrypted or image-only files raise `ResumeParseError` with a readable reason.
2. **Normalisation** – Unicode NFKC, control characters removed, bullets unified, whitespace collapsed (line structure kept).
3. **Sections** – heading-based split (Summary, Skills, Education, Experience, Projects, Certifications, Other); text before the first
   heading is the *contact* block.
4. **Education** – degree level (school 0 · diploma 1 · bachelor 2 · master 3 · PhD 4), field keywords and graduation year.
5. **Experience** – date ranges inside the experience section (`Jan 2021 – Present`, `06/2019 – 08/2019`, `2018 – 2019`), overlaps merged,
   year-only ranges credited conservatively as whole years. A stated "N years of experience" is used only as a flagged fallback.
6. **Projects / certifications** – titles taken from the respective sections.

If something cannot be extracted reliably the value is `None`/empty and an **extraction warning** is added – nothing is invented.

## 2. Skill extraction (`skill_extraction/`)

* `skill_taxonomy.py`: ~85 skills in categories (programming, frontend, backend, database, cloud/DevOps, AI/data, design, testing, CS fundamentals).
  Each has aliases (`reactjs`, `postgres`, `sklearn`, `k8s`, …). **Extend without code:** `Taxonomy.extend({...})` or a JSON file via `SKILL_TAXONOMY_PATH`.
* `skill_extractor.py`: boundary-aware regexes – `Java` ≠ `JavaScript`, `C` ≠ `C++`/`C#`, `Go` ≠ "go to market", `REST` ≠ "rest of the team".
  Case-sensitive aliases for ambiguous short tokens. Names in the contact block are never scanned.
* **Evidence, not proof:** for each skill the engine records mentions, whether it is in the *skills list*, whether it appears in
  *experience/projects/certifications* (context), and snippets. A skill only listed in the skills section is reported under
  "areas to verify" rather than counted as demonstrated depth.
* Job skills outside the taxonomy (e.g. "SAP HANA") are still searched literally. If a job lists no required skills, they are inferred
  from the description and the report says so.

## 3. Semantic similarity (`embeddings/`)

* **Model:** Sentence Transformers, default `sentence-transformers/all-MiniLM-L6-v2` (`AI_MODEL_NAME`), loaded lazily once per process.
  Offline use: download once and point `AI_MODEL_PATH` at the folder (`AI_LOCAL_FILES_ONLY=true`).
* **Texts:** job = `title + required/preferred skills + education + description`; resume = summary, skills, experience, projects,
  certifications, education (contact block excluded, e-mails/URLs/phones stripped) split into ~180-word overlapping chunks.
* **Similarity:** cosine similarity of normalised embeddings per chunk; resume-vs-job similarity = **mean of the top-3 chunk cosines**
  (a long, mixed resume is judged by its most relevant parts). Raw cosine is linearly calibrated to 0–100:
  `score = clip((cos − 0.15) / (0.65 − 0.15)) × 100` (typical MiniLM range for related resume/job pairs; configurable).
* **Fallback (honest):** if the model cannot be loaded (no `sentence-transformers`/torch, no internet, bad path) and `AI_ALLOW_FALLBACK=true`,
  a **TF-IDF (1–2-gram) cosine** is used with its own calibration (0.03–0.30). This is *keyword* similarity, not semantic. The report then
  carries `embeddingBackend = "tfidf-fallback"` and an extraction warning, which the UI shows in "Analysis notes".
  Set `AI_ALLOW_FALLBACK=false` to make screening fail instead.

## 4. Scoring (`screening/score_calculator.py`)

Each component is 0–100 or **None** (not assessable):

| component | formula |
|---|---|
| **Skills** | `100 × (0.8 × required_matched/required + 0.2 × preferred_matched/preferred)`; only-required / only-preferred jobs use what exists |
| **Experience** | job needs `min` years (from text like "2–4 years", else level: Fresher 0, Junior 1, Mid 3, Senior 6). If `min > 0`: `0.7 × min(100, years/min × 100) + 0.3 × (% required skills evidenced in experience/projects)`; years unknown → `None`. Entry-level (`min = 0`): `0.5 × activity + 0.5 × evidence`, activity = 100 (dated experience or ≥2 projects) / 70 (1 project) / 40 (sections present, nothing listed) |
| **Education** | highest degree level vs. required level: ≥ → 100, one below → 60, lower → 30; ×0.8 if a required field (e.g. Computer Science / IT family) is clearly different; `None` if the job states no requirement or the resume's education could not be read |
| **Semantic** | calibrated cosine as above |

**Overall = Σ wᵢ·sᵢ / Σ wᵢ over the components that are available** with defaults `w = {skills .40, experience .25, education .10, semantic .25}`
(`SCORE_WEIGHT_*`). Missing information is *dropped and the weights renormalised* – it is never treated as a zero – and the weights
actually used are stored with the result (`weightsUsed`).

**Report text** (strengths, areas to verify, summary) is rule-based from the numbers and evidence – it cannot say anything the data does not support.

## 5. Recommendations (`recommendation/job_recommender.py`)

Candidate = profile (skills, structured experience/education/projects) merged with the parsed resume if one exists. Every open job is
scored with **the same `screen_parsed` function**; results are ranked by overall score with matching/missing skills and a generated explanation.
Jobs the candidate already applied to are excluded.

## 6. Fairness & privacy

* No name, photo, age, gender, religion, caste, race or other protected attribute is an input; the contact block is excluded from
  embeddings and skill scanning.
* The score never changes an application status – recruiters decide. The UI states this next to every result.
* Resume files are stored with random names outside any public path and are served only through authorised endpoints.

## 7. Background processing and its limits

`POST /api/screening/{job}/analyze` creates a `screening_runs` row and `PENDING` result rows, then FastAPI `BackgroundTasks` processes
them one resume at a time, committing after each. State machine `QUEUED → RUNNING → COMPLETED | FAILED`; per-applicant
`PENDING → COMPLETED | FAILED(+reason)`. A partial unique index prevents two active runs per job; re-running retries failed applicants.

Limitations (appropriate for a college/demo scale; replace with Celery/RQ/Arq for production):
* runs live in the API process – a restart interrupts them (they are marked `FAILED` on startup and can be re-run);
* no parallelism across resumes, and several API workers would each load the embedding model;
* scanned/image-only PDFs are not OCR'd; unusual layouts (multi-column, graphics-heavy) can scramble sections; non-English resumes are unsupported;
* experience is computed from dates in the experience section only; education/field detection is keyword based;
* skill matching is lexical against the taxonomy (synonyms outside it are not understood – the semantic score partly compensates).

## 8. Verification status

* 31 engine tests + 39 backend tests pass (real PDFs/DOCX generated on the fly, real PostgreSQL, real migrations).
* **The Sentence-Transformers model itself could not be downloaded in the build sandbox (HuggingFace was unreachable), so all
  automated runs used the TF-IDF fallback.** The neural path is covered by code review and graceful-failure tests only; on your machine run
  `python -m ai_engine.check_model` (see ai-engine/README.md) to confirm it loads and to see real cosine values, then re-tune `SEMANTIC_FLOOR/CEILING` if needed.
