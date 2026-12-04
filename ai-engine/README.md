# AI engine

Local, explainable resume parsing, skill extraction, semantic matching, screening and job recommendations.
Pure Python, no web framework, no paid API. Full design: [../docs/AI_ARCHITECTURE.md](../docs/AI_ARCHITECTURE.md).

> Layout note: the code lives in the importable package `ai-engine/ai_engine/` (a folder named `ai-engine` cannot be imported).
> Sub-packages follow the brief: `resume_parser/ preprocessing/ skill_extraction/ embeddings/ screening/ recommendation/ models/`.

## Install & test
```bash
pip install -e .            # or: pip install -r requirements.txt
pip install sentence-transformers      # the real semantic model (optional at runtime, strongly recommended)
pytest -q                               # 31 tests (generates real PDF/DOCX resumes)
python -m ai_engine.check_model         # verifies the embedding model
```

## Use
```python
from ai_engine import analyze_resume_against_job, recommend_jobs

job = {"id": "8", "title": "Backend Engineer", "description": "...", "requiredSkills": ["Python", "FastAPI"],
       "preferredSkills": ["Docker"], "experienceLevel": "JUNIOR", "experienceRequired": "2-4 years",
       "educationRequirements": "B.Tech in Computer Science"}
report = analyze_resume_against_job("resume.pdf", job)       # ScreeningReport (see .to_dict())
recs = recommend_jobs({"profile": {...}, "resume_path": "resume.pdf"}, [job, ...], top_k=10)
```
`ScreeningReport`: `overall_score, skill_match_score, experience_score, education_score, semantic_similarity` (0–100 or `None`),
`matching_skills, missing_skills, preferred_skills_matched, strengths, areas_to_verify, screening_summary, extraction_warnings,
analysis_status, embedding_backend, weights_used`.

## Model setup
| Situation | Do this |
|---|---|
| Normal | `pip install sentence-transformers`; the model `AI_MODEL_NAME` (default `sentence-transformers/all-MiniLM-L6-v2`, ~90 MB) downloads on first use into the HuggingFace cache |
| Offline / locked-down | on a connected machine `SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2").save("models/minilm")`, copy the folder, set `AI_MODEL_PATH=/path/models/minilm` and `AI_LOCAL_FILES_ONLY=true` |
| Model unavailable | with `AI_ALLOW_FALLBACK=true` (default) the engine uses TF-IDF similarity and says so in every report; `false` makes analysis fail loudly |

## Configuration (environment or `EngineConfig`)
`AI_MODEL_NAME, AI_MODEL_PATH, AI_LOCAL_FILES_ONLY, AI_ALLOW_FALLBACK, AI_MODEL_CACHE, SKILL_TAXONOMY_PATH, SCORE_WEIGHT_{SKILLS,EXPERIENCE,EDUCATION,SEMANTIC}, SEMANTIC_FLOOR, SEMANTIC_CEILING`.
Add skills without code: a JSON file `{"Snowflake": {"category": "Data", "aliases": ["snowflake db"]}}` referenced by `SKILL_TAXONOMY_PATH`.

## Score formula
`overall = Σ wᵢ·sᵢ / Σ wᵢ` over available components (skills 40 %, experience 25 %, education 10 %, semantic 25 % by default); components that cannot be assessed are dropped, not zeroed.

## Limitations
No OCR · English only · experience needs dated entries · taxonomy-based skills · rule-based explanations · semantic calibration
(floor 0.15 / ceiling 0.65) is a reasoned default that you should re-check with `check_model` and your own resumes · the neural path
was not executable in the build sandbox (see AI_ARCHITECTURE §8). The score is decision support, never a hiring decision.
