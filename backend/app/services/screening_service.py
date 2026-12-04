"""Background screening runs. Single-process design (FastAPI BackgroundTasks) – see docs/AI_ARCHITECTURE.md for limits."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import joinedload

from app.database.session import SessionLocal
from app.integrations import ai_engine
from app.models import Application, Job, ScreeningResult, ScreeningRun
from app.services.notifications import notify

log = logging.getLogger("app.screening")
NOW = lambda: datetime.now(timezone.utc)  # noqa: E731


def recover_interrupted_runs() -> int:
    """Called at startup: runs that were mid-flight when the server stopped can never finish – mark them FAILED so they can be retried."""
    db = SessionLocal()
    try:
        runs = db.scalars(select(ScreeningRun).where(ScreeningRun.status.in_(("QUEUED", "RUNNING")))).all()
        for r in runs:
            r.status, r.finished_at, r.error_message = "FAILED", NOW(), "Interrupted by a server restart. Run the analysis again."
            db.execute(update(ScreeningResult).where(ScreeningResult.job_id == r.job_id, ScreeningResult.screening_status == "PENDING")
                       .values(screening_status="FAILED", error_message="Interrupted by a server restart."))
        db.commit()
        return len(runs)
    finally:
        db.close()


def _friendly(exc: Exception) -> str:
    name = type(exc).__name__
    if name == "ResumeParseError":
        return str(exc)[:480]
    if name == "AIEngineUnavailable":
        return "The AI engine is not installed on the server."
    return "Unexpected error while analysing this resume."


def run_screening(run_id: int) -> None:
    db = SessionLocal()
    try:
        run = db.get(ScreeningRun, run_id)
        if not run:
            return
        run.status, run.started_at = "RUNNING", NOW()
        db.commit()
        job = db.scalar(select(Job).where(Job.id == run.job_id).options(joinedload(Job.recruiter)))
        results = db.scalars(select(ScreeningResult).where(ScreeningResult.job_id == job.id, ScreeningResult.screening_status == "PENDING")
                             .options(joinedload(ScreeningResult.application).joinedload(Application.resume))).unique().all()
        for res in results:
            resume = res.application.resume
            try:
                if not resume or not Path(resume.file_path).is_file():
                    raise ValueError("No resume available for this candidate.")
                rep = ai_engine.screen_resume(resume.file_path, job, res.candidate_id)
                if rep["analysis_status"] != "COMPLETED" or rep["overall_score"] is None:
                    raise ValueError("There was not enough readable information in the resume to compute a score.")
                res.overall_score, res.skill_match_score = rep["overall_score"], rep["skill_match_score"]
                res.experience_score, res.education_score = rep["experience_score"], rep["education_score"]
                res.semantic_similarity = rep["semantic_similarity"]
                res.matching_skills, res.missing_skills = rep["matching_skills"], rep["missing_skills"]
                res.preferred_skills_matched = rep["preferred_skills_matched"]
                res.strengths, res.areas_to_verify = rep["strengths"], rep["areas_to_verify"]
                res.screening_summary, res.extraction_warnings = rep["screening_summary"], rep["extraction_warnings"]
                res.details = {"embeddingBackend": rep["embedding_backend"], "weightsUsed": rep["weights_used"], "rawCosine": rep["raw_cosine"]}
                res.screening_status, res.error_message, res.created_at = "COMPLETED", None, NOW()
            except ValueError as exc:
                res.screening_status, res.error_message = "FAILED", str(exc)[:480]
                run.failed += 1
            except Exception as exc:
                log.exception("screening failed for application %s", res.application_id)
                res.screening_status, res.error_message = "FAILED", _friendly(exc)
                run.failed += 1
            run.processed += 1
            db.commit()  # progress is visible to the polling endpoint after every resume
        ok = run.processed - run.failed
        run.status = "FAILED" if run.total and ok == 0 else "COMPLETED"
        if run.status == "FAILED":
            run.error_message = "None of the resumes could be analysed. Open an applicant to see the reason."
        run.finished_at = NOW()
        notify(db, job.recruiter.user_id, "SCREENING_COMPLETE", "AI screening finished",
               f"{ok} of {run.total} applicants analysed for {job.title}" + (f" ({run.failed} failed)." if run.failed else "."), f"/recruiter/screening/{job.id}")
        db.commit()
    except Exception as exc:
        log.exception("screening run %s crashed", run_id)
        db.rollback()
        run = db.get(ScreeningRun, run_id)
        if run:
            run.status, run.finished_at, run.error_message = "FAILED", NOW(), "The screening run stopped unexpectedly."
            db.execute(update(ScreeningResult).where(ScreeningResult.job_id == run.job_id, ScreeningResult.screening_status == "PENDING")
                       .values(screening_status="FAILED", error_message="The screening run stopped unexpectedly."))
            db.commit()
    finally:
        db.close()
