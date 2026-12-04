from __future__ import annotations

from datetime import date

from fastapi import APIRouter, BackgroundTasks, Request, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload

from app.core.deps import DB, CandidateCtx, CandidateUser
from app.core.errors import ApiError
from app.database.session import SessionLocal
from app.integrations import ai_engine
from app.models import Application, Bookmark, Job, Resume
from app.schemas.application import ApplicationOut
from app.schemas.candidate import BookmarkIn, CandidateProfileOut, CandidateProfileUpdate, ResumeOut, UrlOut
from app.schemas.job import JobOut, RecommendedJobOut
from app.schemas.misc import CandidateDashboardOut, CandidateTotals
from app.services import files
from app.services.serializers import application_out, job_out, profile_completion, profile_out, resume_out

router = APIRouter(prefix="/api/candidates", tags=["candidates"])


def _open_jobs_stmt():
    return (select(Job).options(joinedload(Job.company)).where(Job.is_active.is_(True), Job.is_flagged.is_(False), Job.application_deadline >= date.today()))


def current_resume(db, profile) -> Resume | None:
    return db.scalar(select(Resume).where(Resume.candidate_id == profile.id, Resume.is_active.is_(True)))


def _profile_dict(profile) -> dict:
    return profile_out(profile).model_dump(by_alias=True)


def _recommendations(db, profile, limit: int) -> list[RecommendedJobOut]:
    applied = set(db.scalars(select(Application.job_id).where(Application.candidate_id == profile.id)))
    jobs = [j for j in db.scalars(_open_jobs_stmt().order_by(Job.created_at.desc()).limit(150)).unique() if j.id not in applied]
    if not jobs:
        return []
    resume = current_resume(db, profile)
    try:
        recs = ai_engine.recommend(_profile_dict(profile), resume.file_path if resume else None, jobs, top_k=limit)
    except ai_engine.AIEngineUnavailable:
        return []
    by_id = {str(j.id): j for j in jobs}
    out = []
    for r in recs:
        j = by_id.get(str(r["job_id"]))
        if j:
            base = job_out(j).model_dump()
            out.append(RecommendedJobOut(**base, match_score=r["compatibility_score"], match_explanation=r["explanation"],
                                         matching_skills=r["matching_skills"], missing_skills=r["missing_skills"]))
    return out


@router.get("/dashboard", response_model=CandidateDashboardOut)
def dashboard(user: CandidateUser, profile: CandidateCtx, db: DB):
    apps = list(db.scalars(select(Application).where(Application.candidate_id == profile.id).options(
        joinedload(Application.job).joinedload(Job.company), selectinload(Application.events)).order_by(Application.applied_at.desc())).unique())
    resume = current_resume(db, profile)
    st = [a.application_status for a in apps]
    return CandidateDashboardOut(
        profile_completion=profile_completion(profile, resume is not None), resume=resume_out(resume),
        totals=CandidateTotals(applications=len(apps), shortlisted=sum(s in ("SHORTLISTED", "INTERVIEW", "SELECTED") for s in st),
                               rejected=st.count("REJECTED"), interviews=st.count("INTERVIEW")),
        recommended_jobs=_recommendations(db, profile, 3), recent_activity=[application_out(a) for a in apps[:5]],
    )


@router.get("/profile", response_model=CandidateProfileOut)
def get_profile(user: CandidateUser, profile: CandidateCtx):
    return profile_out(profile)


def _clean_skills(skills: list[str]) -> list[str]:
    out: list[str] = []
    for s in skills:
        s = " ".join(str(s).split())[:60]
        if s and s.lower() not in {x.lower() for x in out}:
            out.append(s)
    return out


@router.put("/profile", response_model=CandidateProfileOut)
def update_profile(body: CandidateProfileUpdate, user: CandidateUser, profile: CandidateCtx, db: DB):
    data = body.model_dump(exclude_unset=True)
    if "full_name" in data and data["full_name"]:
        user.full_name = data["full_name"]
    for f in ("phone", "location", "headline", "summary", "college", "degree", "graduation_year", "linkedin_url", "github_url", "portfolio_url"):
        if f in data:
            setattr(profile, f, data[f] or None)
    for f in ("education", "experience", "projects", "certifications"):
        if getattr(body, f) is not None:
            setattr(profile, f, [m.model_dump(by_alias=True) for m in getattr(body, f)])
    if body.skills is not None:
        profile.skills = _clean_skills(body.skills)
    db.commit()
    return profile_out(profile)


@router.post("/profile/avatar", response_model=UrlOut)
async def upload_avatar(file: UploadFile, user: CandidateUser, db: DB):
    url = await files.save_image(file)
    files.delete_media(user.avatar_url)
    user.avatar_url = url
    db.commit()
    return UrlOut(url=files.public_url(url))


# ------------------------------------------------------------------ resume
def _parse_in_background(resume_id: int) -> None:
    """Runs the AI engine's parser on the stored file and records PARSED / FAILED (with a readable reason)."""
    db = SessionLocal()
    try:
        r = db.get(Resume, resume_id)
        if not r:
            return
        r.parse_status = "PARSING"
        db.commit()
        try:
            r.parsed_data = ai_engine.parse_resume_summary(r.file_path)
            r.parse_status, r.parse_error = "PARSED", None
        except Exception as exc:  # ResumeParseError or engine problems
            r.parse_status, r.parse_error = "FAILED", str(exc)[:480]
        db.commit()
    finally:
        db.close()


@router.get("/resume", response_model=ResumeOut | None)
def get_resume(user: CandidateUser, profile: CandidateCtx, db: DB):
    return resume_out(current_resume(db, profile))


@router.post("/resume/upload", response_model=ResumeOut, status_code=201)
async def upload_resume(file: UploadFile, background: BackgroundTasks, user: CandidateUser, profile: CandidateCtx, db: DB):
    stored, path, mime, size, display = await files.save_resume(file)
    old = current_resume(db, profile)
    try:
        if old:
            old_path = old.file_path
            db.delete(old)
            db.flush()
        new = Resume(candidate_id=profile.id, original_filename=display, stored_filename=stored, file_path=path, file_type=mime,
                     file_size=size, parse_status="UPLOADED", is_active=True)
        db.add(new)
        db.flush()
        # existing applications now point at the latest resume so recruiters always see the current file
        db.execute(update(Application).where(Application.candidate_id == profile.id).values(resume_id=new.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        files.delete_file(path)
        raise ApiError(409, "Could not store the resume. Please try again.")
    if old:
        files.delete_file(old_path)
    background.add_task(_parse_in_background, new.id)
    return resume_out(new)


@router.delete("/resume", status_code=204)
def delete_resume(user: CandidateUser, profile: CandidateCtx, db: DB):
    r = current_resume(db, profile)
    if not r:
        raise ApiError(404, "No resume to delete.")
    path = r.file_path
    db.delete(r)
    db.commit()
    files.delete_file(path)
    return Response(status_code=204)


@router.get("/resume/download")
def download_resume(user: CandidateUser, profile: CandidateCtx, db: DB):
    r = current_resume(db, profile)
    if not r:
        raise ApiError(404, "No resume uploaded.")
    return resume_response(r)


def resume_response(r: Resume) -> FileResponse:
    from pathlib import Path

    if not Path(r.file_path).is_file():
        raise ApiError(404, "The resume file is no longer available.")
    return FileResponse(r.file_path, media_type=r.file_type, filename=r.original_filename,
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


# ------------------------------------------------------------ applications etc.
@router.get("/applications", response_model=list[ApplicationOut])
def my_applications(user: CandidateUser, profile: CandidateCtx, db: DB):
    apps = db.scalars(select(Application).where(Application.candidate_id == profile.id).options(
        joinedload(Application.job).joinedload(Job.company), selectinload(Application.events)).order_by(Application.applied_at.desc())).unique()
    return [application_out(a) for a in apps]


@router.get("/recommended-jobs", response_model=list[RecommendedJobOut])
def recommended_jobs(user: CandidateUser, profile: CandidateCtx, db: DB, limit: int = 10):
    return _recommendations(db, profile, max(1, min(limit, 30)))


@router.get("/bookmarks", response_model=list[JobOut])
def list_bookmarks(user: CandidateUser, profile: CandidateCtx, db: DB):
    jobs = db.scalars(select(Job).join(Bookmark, Bookmark.job_id == Job.id).where(Bookmark.candidate_id == profile.id)
                      .options(joinedload(Job.company)).order_by(Bookmark.created_at.desc())).unique()
    return [job_out(j) for j in jobs]


@router.post("/bookmarks", status_code=201, response_model=JobOut)
def add_bookmark(body: BookmarkIn, user: CandidateUser, profile: CandidateCtx, db: DB):
    job = db.get(Job, int(body.job_id)) if body.job_id.isdigit() else None
    if not job or not job.is_active:
        raise ApiError(404, "Job not found.")
    if not db.scalar(select(Bookmark.id).where(Bookmark.candidate_id == profile.id, Bookmark.job_id == job.id)):
        db.add(Bookmark(candidate_id=profile.id, job_id=job.id))
        db.commit()
    return job_out(job)


@router.delete("/bookmarks/{job_id}", status_code=204)
def remove_bookmark(job_id: int, user: CandidateUser, profile: CandidateCtx, db: DB):
    b = db.scalar(select(Bookmark).where(Bookmark.candidate_id == profile.id, Bookmark.job_id == job_id))
    if b:
        db.delete(b)
        db.commit()
    return Response(status_code=204)
