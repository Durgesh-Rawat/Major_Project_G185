from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.core.deps import DB, RecruiterCtx, RecruiterUser
from app.core.errors import ApiError
from app.models import Application, CandidateProfile, ScreeningResult, ScreeningRun
from app.routers.jobs import get_owned_job
from app.schemas.screening import AnalyzeOut, ScreeningResultOut
from app.services.screening_service import run_screening
from app.services.serializers import screening_out

router = APIRouter(prefix="/api/screening", tags=["screening"])


def _run_out(job_id: int, run: ScreeningRun | None, message: str | None = None) -> AnalyzeOut:
    if run is None:
        return AnalyzeOut(job_id=str(job_id), status="COMPLETED", message=message or "No screening has been run yet.")
    return AnalyzeOut(job_id=str(job_id), run_id=str(run.id), status=run.status, total=run.total, processed=run.processed, failed=run.failed,
                      analyzed=(run.processed - run.failed) if run.status in ("COMPLETED", "FAILED") else None,
                      message=message or run.error_message)


def _latest_run(db, job_id: int) -> ScreeningRun | None:
    return db.scalar(select(ScreeningRun).where(ScreeningRun.job_id == job_id).order_by(ScreeningRun.id.desc()).limit(1))


@router.post("/{job_id}/analyze", response_model=AnalyzeOut, status_code=202)
def analyze(job_id: int, background: BackgroundTasks, response: Response, user: RecruiterUser, rec: RecruiterCtx, db: DB, rescreen: bool = False):
    """Queue AI screening for this job's applicants that have no completed result (failed ones are retried).
    `rescreen=true` re-analyses everyone (e.g. after a candidate replaced their resume or the job changed)."""
    job = get_owned_job(db, job_id, rec)
    active = db.scalar(select(ScreeningRun).where(ScreeningRun.job_id == job.id, ScreeningRun.status.in_(("QUEUED", "RUNNING"))))
    if active:
        response.status_code = 200
        return _run_out(job.id, active, "A screening for this job is already in progress.")

    apps = db.scalars(select(Application).where(Application.job_id == job.id).options(joinedload(Application.screening))).unique().all()
    todo = [a for a in apps if rescreen or not a.screening or a.screening.screening_status != "COMPLETED"]
    if not apps:
        response.status_code = 200
        return AnalyzeOut(job_id=str(job.id), status="COMPLETED", analyzed=0, total=0, message="This job has no applicants yet.")
    if not todo:
        response.status_code = 200
        return AnalyzeOut(job_id=str(job.id), status="COMPLETED", analyzed=0, total=0, message="All applicants are already screened.")

    run = ScreeningRun(job_id=job.id, requested_by=user.id, status="QUEUED", total=len(todo))
    db.add(run)
    try:
        for a in todo:
            if a.screening:
                r = a.screening
                r.screening_status, r.error_message = "PENDING", None
            else:
                db.add(ScreeningResult(candidate_id=a.candidate_id, job_id=job.id, application_id=a.id, screening_status="PENDING"))
        db.commit()
    except IntegrityError:  # two requests raced: the partial unique index allows one active run per job
        db.rollback()
        response.status_code = 200
        return _run_out(job.id, db.scalar(select(ScreeningRun).where(ScreeningRun.job_id == job.id, ScreeningRun.status.in_(("QUEUED", "RUNNING")))),
                        "A screening for this job is already in progress.")
    background.add_task(run_screening, run.id)
    return _run_out(job.id, run)


@router.get("/{job_id}/status", response_model=AnalyzeOut)
def status(job_id: int, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    job = get_owned_job(db, job_id, rec)
    return _run_out(job.id, _latest_run(db, job.id))


@router.get("/{job_id}/results", response_model=list[ScreeningResultOut])
def results(job_id: int, user: RecruiterUser, rec: RecruiterCtx, db: DB,
            min_score: Annotated[float | None, Query(alias="minScore", ge=0, le=100)] = None,
            max_score: Annotated[float | None, Query(alias="maxScore", ge=0, le=100)] = None, sort: str = "score_desc"):
    job = get_owned_job(db, job_id, rec)
    stmt = (select(ScreeningResult, CandidateProfile).join(CandidateProfile, CandidateProfile.id == ScreeningResult.candidate_id)
            .options(joinedload(CandidateProfile.user)).where(ScreeningResult.job_id == job.id, ScreeningResult.screening_status == "COMPLETED"))
    if min_score is not None:
        stmt = stmt.where(ScreeningResult.overall_score >= min_score)
    if max_score is not None:
        stmt = stmt.where(ScreeningResult.overall_score <= max_score)
    stmt = stmt.order_by(ScreeningResult.overall_score.asc() if sort == "score_asc" else ScreeningResult.overall_score.desc(), ScreeningResult.id)
    return [screening_out(r, c.user.full_name) for r, c in db.execute(stmt).unique().all()]


@router.get("/{job_id}/results/{candidate_id}", response_model=ScreeningResultOut)
def result_for_candidate(job_id: int, candidate_id: int, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    job = get_owned_job(db, job_id, rec)
    row = db.execute(select(ScreeningResult, CandidateProfile).join(CandidateProfile, CandidateProfile.id == ScreeningResult.candidate_id)
                     .options(joinedload(CandidateProfile.user))
                     .where(ScreeningResult.job_id == job.id, ScreeningResult.candidate_id == candidate_id, ScreeningResult.screening_status == "COMPLETED")).unique().first()
    if not row:
        raise ApiError(404, "No completed screening result for this candidate.")
    return screening_out(row[0], row[1].user.full_name)
