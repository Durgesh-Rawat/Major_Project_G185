from __future__ import annotations

from datetime import date

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from app.core.deps import DB, CandidateCtx, CandidateUser, RecruiterCtx, RecruiterUser
from app.core.errors import ApiError
from app.models import Application, ApplicationEvent, CandidateProfile, Job, Resume
from app.schemas.application import ApplicantOut, ApplicationOut, ApplyIn, StatusUpdateIn
from app.services.notifications import notify
from app.services.serializers import applicant_out, application_out

router = APIRouter(prefix="/api/applications", tags=["applications"])

STATUS_LABEL = {"APPLIED": "received", "UNDER_REVIEW": "under review", "SHORTLISTED": "shortlisted", "INTERVIEW": "moved to interview",
                "SELECTED": "selected", "REJECTED": "not progressed"}


def _load(db, app_id: int) -> Application | None:
    return db.scalar(select(Application).where(Application.id == app_id).options(
        joinedload(Application.job).joinedload(Job.company), joinedload(Application.candidate).joinedload(CandidateProfile.user),
        joinedload(Application.resume), joinedload(Application.screening), selectinload(Application.events)))


@router.post("", response_model=ApplicationOut, status_code=201)
def apply(body: ApplyIn, user: CandidateUser, profile: CandidateCtx, db: DB):
    job = db.get(Job, int(body.job_id)) if body.job_id.isdigit() else None
    if not job or not job.is_active or job.is_flagged:
        raise ApiError(404, "This job is not available.")
    if job.application_deadline < date.today():
        raise ApiError(400, "The application deadline for this job has passed.", "JOB_CLOSED")
    resume = db.scalar(select(Resume).where(Resume.candidate_id == profile.id, Resume.is_active.is_(True)))
    if not resume:
        raise ApiError(400, "Please upload a resume before applying.", "RESUME_REQUIRED")
    if db.scalar(select(Application.id).where(Application.candidate_id == profile.id, Application.job_id == job.id)):
        raise ApiError(409, "You have already applied to this job.", "ALREADY_APPLIED")
    app = Application(candidate_id=profile.id, job_id=job.id, resume_id=resume.id, application_status="APPLIED")
    app.events.append(ApplicationEvent(status="APPLIED", note="Application submitted"))
    db.add(app)
    try:
        db.flush()
        notify(db, job.recruiter.user_id, "NEW_APPLICANT", "New applicant", f"{user.full_name} applied for {job.title}.", f"/recruiter/candidates/{app.id}")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "You have already applied to this job.", "ALREADY_APPLIED")
    return application_out(_load(db, app.id))


@router.get("", response_model=list[ApplicationOut])
def list_mine(user: CandidateUser, profile: CandidateCtx, db: DB):
    apps = db.scalars(select(Application).where(Application.candidate_id == profile.id).options(
        joinedload(Application.job).joinedload(Job.company), selectinload(Application.events)).order_by(Application.applied_at.desc())).unique()
    return [application_out(a) for a in apps]


@router.get("/{application_id}", response_model=ApplicationOut)
def get_one(application_id: int, user: CandidateUser, profile: CandidateCtx, db: DB):
    a = _load(db, application_id)
    if not a or a.candidate_id != profile.id:  # also hides other people's applications
        raise ApiError(404, "Application not found.")
    return application_out(a)


@router.patch("/{application_id}/status", response_model=ApplicantOut)
def update_status(application_id: int, body: StatusUpdateIn, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    a = _load(db, application_id)
    if not a or a.job.recruiter_id != rec.id:
        raise ApiError(404, "Application not found.")
    if a.application_status != body.status:
        a.application_status = body.status
        a.events.append(ApplicationEvent(status=body.status, note=body.note))
        ntype = body.status if body.status in ("SHORTLISTED", "INTERVIEW") else "APPLICATION_UPDATE"
        notify(db, a.candidate.user_id, ntype, "Application update",
               f"Your application for {a.job.title} at {a.job.company.company_name} is now {STATUS_LABEL[body.status]}.", "/candidate/applications")
        db.commit()
    return applicant_out(a)
