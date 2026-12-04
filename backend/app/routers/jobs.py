from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import DB, CandidateUser, CurrentUser, RecruiterCtx, RecruiterUser, get_current_user
from app.core.errors import ApiError
from app.models import Application, Job, User
from app.schemas.common import Paginated
from app.schemas.job import JobActiveIn, JobFormIn, JobOut, ReportIn
from app.services.serializers import job_out
from app.utils.pagination import Pager, paginate

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

SORTS = {
    "newest": [Job.created_at.desc(), Job.id.desc()],
    "oldest": [Job.created_at.asc(), Job.id.asc()],
    "title": [func.lower(Job.title).asc(), Job.id.asc()],
    "salary_high": [Job.salary_max.desc().nulls_last(), Job.id.desc()],
}


def optional_user(request: Request, db: DB) -> User | None:
    if not request.cookies.get(get_settings().cookie_name):
        return None
    try:
        return get_current_user(request, db)
    except ApiError:
        return None


OptionalUser = Annotated[User | None, Depends(optional_user)]


def apply_job_filters(stmt, q: str | None, location: str | None, employment_type: str | None, experience_level: str | None, skills: list[str] | None):
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.description.ilike(like), Job.location.ilike(like), cast(Job.required_skills, Text).ilike(like)))
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location.strip()}%"))
    if employment_type:
        stmt = stmt.where(Job.employment_type == employment_type)
    if experience_level:
        stmt = stmt.where(Job.experience_level == experience_level)
    if skills:
        stmt = stmt.where(or_(*[cast(Job.required_skills, Text).ilike(f'%"{s.strip()}"%') | cast(Job.preferred_skills, Text).ilike(f'%"{s.strip()}"%') for s in skills if s.strip()]))
    return stmt


def get_owned_job(db: Session, job_id: int, rec) -> Job:
    job = db.get(Job, job_id)
    if not job or job.recruiter_id != rec.id:
        raise ApiError(404, "Job not found.")
    return job


@router.get("", response_model=Paginated[JobOut])
def list_jobs(db: DB, pager: Pager, q: str | None = None, location: str | None = None,
              employment_type: Annotated[str | None, Query(alias="employmentType")] = None,
              experience_level: Annotated[str | None, Query(alias="experienceLevel")] = None,
              skills: Annotated[list[str] | None, Query()] = None, sort: str = "newest",
              company_id: Annotated[int | None, Query(alias="companyId")] = None):
    """Public job board: only active, unflagged jobs whose deadline has not passed."""
    if employment_type and employment_type not in {"FULL_TIME", "PART_TIME", "INTERNSHIP", "CONTRACT", "REMOTE"}:
        raise ApiError(422, "Invalid employmentType.")
    if experience_level and experience_level not in {"FRESHER", "JUNIOR", "MID", "SENIOR"}:
        raise ApiError(422, "Invalid experienceLevel.")
    stmt = select(Job).options(joinedload(Job.company)).where(Job.is_active.is_(True), Job.is_flagged.is_(False), Job.application_deadline >= date.today())
    if company_id:
        stmt = stmt.where(Job.company_id == company_id)
    stmt = apply_job_filters(stmt, q, location, employment_type, experience_level, skills).order_by(*SORTS.get(sort, SORTS["newest"]))
    rows, total = paginate(db, stmt, pager)
    return Paginated[JobOut](items=[job_out(r[0]) for r in rows], total=total, page=pager.page, page_size=pager.page_size)


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: DB, user: OptionalUser):
    job = db.scalar(select(Job).options(joinedload(Job.company)).where(Job.id == job_id))
    if not job:
        raise ApiError(404, "Job not found.")
    visible = job.is_active and not job.is_flagged
    if not visible:
        owner = user and user.role == "RECRUITER" and job.recruiter.user_id == user.id
        if not (owner or (user and user.role == "ADMIN")):
            raise ApiError(404, "Job not found.")
    return job_out(job, admin=bool(user and user.role == "ADMIN"))


def _apply_form(job: Job, body: JobFormIn) -> None:
    job.title, job.description = body.title, body.description
    job.required_skills, job.preferred_skills = body.required_skills, body.preferred_skills
    job.experience_level, job.experience_required = body.experience_level, body.experience_required
    job.education_requirements, job.location = body.education_requirements, body.location
    job.salary_min, job.salary_max, job.employment_type = body.salary_min, body.salary_max, body.employment_type
    job.openings, job.application_deadline = body.openings, body.deadline


@router.post("", response_model=JobOut, status_code=201)
def create_job(body: JobFormIn, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    if not rec.company_id:
        raise ApiError(400, "Create your company profile before posting jobs.", "COMPANY_REQUIRED")
    job = Job(recruiter_id=rec.id, company_id=rec.company_id, title=body.title, description=body.description, location=body.location,
              experience_level=body.experience_level, employment_type=body.employment_type, application_deadline=body.deadline)
    _apply_form(job, body)
    db.add(job)
    db.commit()
    return job_out(job, applicants_count=0)


@router.put("/{job_id}", response_model=JobOut)
def update_job(job_id: int, body: JobFormIn, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    job = get_owned_job(db, job_id, rec)
    _apply_form(job, body)
    db.commit()
    return job_out(job, applicants_count=_count(db, job.id))


def _count(db: Session, job_id: int) -> int:
    return db.scalar(select(func.count(Application.id)).where(Application.job_id == job_id)) or 0


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: int, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    job = get_owned_job(db, job_id, rec)
    db.delete(job)
    db.commit()


@router.patch("/{job_id}/active", response_model=JobOut)
def set_active(job_id: int, body: JobActiveIn, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    job = get_owned_job(db, job_id, rec)
    job.is_active = body.is_active
    db.commit()
    return job_out(job, applicants_count=_count(db, job.id))


@router.post("/{job_id}/report", status_code=204)
def report_job(job_id: int, body: ReportIn, user: CandidateUser, db: DB):
    """Candidates can report a posting; admins review it under Jobs -> Reported."""
    job = db.get(Job, job_id)
    if not job or not job.is_active:
        raise ApiError(404, "Job not found.")
    job.is_flagged, job.flag_reason = True, body.reason
    db.commit()
