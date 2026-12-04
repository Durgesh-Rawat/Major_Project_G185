from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Query, UploadFile
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import joinedload, selectinload

from app.core.deps import DB, RecruiterCtx, RecruiterUser
from app.core.errors import ApiError
from app.models import Application, CandidateProfile, Company, Job, Resume, ScreeningResult
from app.routers.candidates import resume_response
from app.routers.jobs import SORTS, get_owned_job
from app.schemas.application import ApplicantOut
from app.schemas.common import Paginated
from app.schemas.job import JobOut
from app.schemas.candidate import UrlOut
from app.schemas.recruiter import (CandidateDetailsOut, CompanyOut, CompanyUpdate, JobPerformanceOut, RecruiterDashboardOut, RecruiterTotals,
                                   ScreeningActivityOut, TimePointOut)
from app.services import files
from app.services.serializers import applicant_out, company_out, job_out, profile_out, resume_out, screening_out
from app.utils.pagination import Pager, paginate

router = APIRouter(prefix="/api/recruiter", tags=["recruiter"])
PROGRESSED = ("SHORTLISTED", "INTERVIEW", "SELECTED")


def _app_stmt(rec):
    return (select(Application).join(Job, Job.id == Application.job_id).where(Job.recruiter_id == rec.id).options(
        joinedload(Application.job), joinedload(Application.candidate).joinedload(CandidateProfile.user),
        joinedload(Application.resume), joinedload(Application.screening)))


@router.get("/dashboard", response_model=RecruiterDashboardOut)
def dashboard(user: RecruiterUser, rec: RecruiterCtx, db: DB):
    apps = list(db.scalars(_app_stmt(rec).order_by(Application.applied_at.desc())).unique())
    jobs = list(db.scalars(select(Job).where(Job.recruiter_id == rec.id)))
    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    trend = [TimePointOut(label=d.strftime("%a"), value=sum(1 for a in apps if a.applied_at.astimezone(timezone.utc).date() == d)) for d in days]
    perf = []
    for j in jobs:
        lst = [a for a in apps if a.job_id == j.id]
        if lst:
            perf.append(JobPerformanceOut(job_id=str(j.id), title=j.title if len(j.title) <= 22 else j.title[:22] + "…", applicants=len(lst),
                                          shortlisted=sum(a.application_status in PROGRESSED for a in lst)))
    scr = [a.screening.screening_status if a.screening else "NOT_SCREENED" for a in apps]
    return RecruiterDashboardOut(
        totals=RecruiterTotals(active_jobs=sum(j.is_active for j in jobs), applicants=len(apps),
                               shortlisted=sum(a.application_status in PROGRESSED for a in apps), rejected=sum(a.application_status == "REJECTED" for a in apps)),
        recent_applications=[applicant_out(a) for a in apps[:6]], job_performance=perf, applications_trend=trend,
        screening_activity=ScreeningActivityOut(screened=scr.count("COMPLETED"), pending=scr.count("PENDING"),
                                                not_screened=scr.count("NOT_SCREENED") + scr.count("FAILED")),
    )


# ------------------------------------------------------------------- jobs
@router.get("/jobs", response_model=Paginated[JobOut])
def my_jobs(user: RecruiterUser, rec: RecruiterCtx, db: DB, pager: Pager, q: str | None = None,
            is_active: Annotated[bool | None, Query(alias="isActive")] = None,
            employment_type: Annotated[str | None, Query(alias="employmentType")] = None, sort: str = "newest"):
    counts = select(Application.job_id, func.count(Application.id).label("n")).group_by(Application.job_id).subquery()
    stmt = select(Job, func.coalesce(counts.c.n, 0)).outerjoin(counts, counts.c.job_id == Job.id).options(joinedload(Job.company)).where(Job.recruiter_id == rec.id)
    if q:
        stmt = stmt.where(or_(Job.title.ilike(f"%{q}%"), Job.location.ilike(f"%{q}%")))
    if is_active is not None:
        stmt = stmt.where(Job.is_active.is_(is_active))
    if employment_type:
        stmt = stmt.where(Job.employment_type == employment_type)
    rows, total = paginate(db, stmt.order_by(*SORTS.get(sort, SORTS["newest"])), pager)
    return Paginated[JobOut](items=[job_out(j, applicants_count=n) for j, n in rows], total=total, page=pager.page, page_size=pager.page_size)


# -------------------------------------------------------------- applicants
def _applicants(db, rec, pager, job_id, q, status, screening_status, min_score, max_score, sort) -> Paginated[ApplicantOut]:
    stmt = (select(Application).join(Job, Job.id == Application.job_id).join(CandidateProfile, CandidateProfile.id == Application.candidate_id)
            .join(CandidateProfile.user.property.mapper.class_, CandidateProfile.user_id == CandidateProfile.user.property.mapper.class_.id)
            .outerjoin(ScreeningResult, ScreeningResult.application_id == Application.id).where(Job.recruiter_id == rec.id))
    User = CandidateProfile.user.property.mapper.class_
    if job_id:
        stmt = stmt.where(Application.job_id == job_id)
    if q:
        stmt = stmt.where(or_(User.full_name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")))
    if status:
        stmt = stmt.where(Application.application_status == status)
    if screening_status == "NOT_SCREENED":
        stmt = stmt.where(ScreeningResult.id.is_(None))
    elif screening_status:
        stmt = stmt.where(ScreeningResult.screening_status == screening_status)
    done = and_(ScreeningResult.screening_status == "COMPLETED")
    if min_score is not None:
        stmt = stmt.where(done, ScreeningResult.overall_score >= min_score)
    if max_score is not None:
        stmt = stmt.where(done, ScreeningResult.overall_score <= max_score)
    order = {"score_desc": [ScreeningResult.overall_score.desc().nulls_last()], "score_asc": [ScreeningResult.overall_score.asc().nulls_last()],
             "name": [func.lower(User.full_name)], "oldest": [Application.applied_at.asc()]}.get(sort or "", [Application.applied_at.desc()])
    stmt = stmt.options(joinedload(Application.job), joinedload(Application.candidate).joinedload(CandidateProfile.user),
                        joinedload(Application.resume), joinedload(Application.screening)).order_by(*order, Application.id)
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).options().with_only_columns(Application.id).subquery())) or 0
    rows = db.scalars(stmt.limit(pager.page_size).offset(pager.offset)).unique().all()
    return Paginated[ApplicantOut](items=[applicant_out(a) for a in rows], total=total, page=pager.page, page_size=pager.page_size)


Q = Annotated[str | None, Query()]


@router.get("/applicants", response_model=Paginated[ApplicantOut])
def all_applicants(user: RecruiterUser, rec: RecruiterCtx, db: DB, pager: Pager, q: Q = None,
                   job_id: Annotated[int | None, Query(alias="jobId")] = None, status: Q = None,
                   screening_status: Annotated[str | None, Query(alias="screeningStatus")] = None,
                   min_score: Annotated[float | None, Query(alias="minScore")] = None, max_score: Annotated[float | None, Query(alias="maxScore")] = None,
                   sort: str = "newest"):
    return _applicants(db, rec, pager, job_id, q, status, screening_status, min_score, max_score, sort)


@router.get("/jobs/{job_id}/applicants", response_model=Paginated[ApplicantOut])
def job_applicants(job_id: int, user: RecruiterUser, rec: RecruiterCtx, db: DB, pager: Pager, q: Q = None, status: Q = None,
                   screening_status: Annotated[str | None, Query(alias="screeningStatus")] = None,
                   min_score: Annotated[float | None, Query(alias="minScore")] = None, max_score: Annotated[float | None, Query(alias="maxScore")] = None,
                   sort: str = "newest"):
    get_owned_job(db, job_id, rec)
    return _applicants(db, rec, pager, job_id, q, status, screening_status, min_score, max_score, sort)


def _owned_application(db, rec, application_id: int) -> Application:
    a = db.scalar(_app_stmt(rec).where(Application.id == application_id))
    if not a:
        raise ApiError(404, "Applicant not found.")
    return a


@router.get("/applications/{application_id}", response_model=CandidateDetailsOut)
def applicant_details(application_id: int, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    a = _owned_application(db, rec, application_id)
    res = a.screening if a.screening and a.screening.screening_status == "COMPLETED" else None
    return CandidateDetailsOut(applicant=applicant_out(a), profile=profile_out(a.candidate), resume=resume_out(a.resume),
                               screening=screening_out(res, a.candidate.user.full_name) if res else None)


@router.get("/applications/{application_id}/resume")
def applicant_resume(application_id: int, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    a = _owned_application(db, rec, application_id)  # ownership: only recruiters of the job the candidate applied to
    if not a.resume:
        raise ApiError(404, "This candidate has no resume on file.")
    return resume_response(a.resume)


@router.get("/candidates/{candidate_id}/resume")
def candidate_resume(candidate_id: int, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    """Resume download for a candidate who applied to one of THIS recruiter's jobs (otherwise 404)."""
    a = db.scalar(_app_stmt(rec).where(Application.candidate_id == candidate_id).order_by(Application.applied_at.desc()).limit(1))
    if not a or not a.resume:
        raise ApiError(404, "Resume not found.")
    return resume_response(a.resume)


@router.get("/applicants/{candidate_id}")
def applicant_by_candidate(candidate_id: int, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    """Convenience lookup by candidate id: returns the details of that candidate's most recent application to one of your jobs."""
    a = db.scalar(_app_stmt(rec).where(Application.candidate_id == candidate_id).order_by(Application.applied_at.desc()).limit(1))
    if not a:
        raise ApiError(404, "Applicant not found.")
    return applicant_details(a.id, user, rec, db)


# ---------------------------------------------------------------- company
def _company(db, rec) -> Company:
    if rec.company:
        return rec.company
    c = Company(company_name="My company")
    db.add(c)
    db.flush()
    rec.company_id = c.id
    return c


@router.get("/company", response_model=CompanyOut)
def get_company(user: RecruiterUser, rec: RecruiterCtx, db: DB):
    c = _company(db, rec)
    db.commit()
    return company_out(c)


@router.put("/company", response_model=CompanyOut)
def update_company(body: CompanyUpdate, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    c = _company(db, rec)
    data = body.model_dump(exclude_unset=True)
    if data.get("name"):
        c.company_name = data["name"]
    for f in ("description", "website", "location", "industry", "size"):
        if f in data:
            setattr(c, f, data[f] or ("" if f == "description" else None))
    db.commit()
    return company_out(c)


@router.post("/company/logo", response_model=UrlOut)
async def upload_logo(file: UploadFile, user: RecruiterUser, rec: RecruiterCtx, db: DB):
    c = _company(db, rec)
    url = await files.save_image(file)
    files.delete_media(c.logo)
    c.logo = url
    db.commit()
    return UrlOut(url=files.public_url(url))
