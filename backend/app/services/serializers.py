"""ORM -> API schema conversion (all wire names are camelCase via the schema aliases)."""
from __future__ import annotations

from app.models import Application, CandidateProfile, Company, Job, Resume, ScreeningResult, User
from app.schemas.application import ApplicantOut, ApplicationEventOut, ApplicationOut
from app.schemas.auth import UserOut
from app.schemas.candidate import CandidateProfileOut, ResumeOut
from app.schemas.job import JobOut
from app.schemas.recruiter import CompanyOut
from app.schemas.screening import ScreeningResultOut
from .files import public_url


def user_out(u: User) -> UserOut:
    return UserOut(id=str(u.id), name=u.full_name, email=u.email, role=u.role, avatar_url=public_url(u.avatar_url), is_active=u.is_active, created_at=u.created_at)


def profile_out(p: CandidateProfile) -> CandidateProfileOut:
    return CandidateProfileOut.model_validate({
        "id": str(p.id), "fullName": p.user.full_name, "email": p.user.email, "phone": p.phone, "location": p.location,
        "avatarUrl": public_url(p.user.avatar_url), "headline": p.headline, "summary": p.summary, "college": p.college,
        "degree": p.degree, "graduationYear": p.graduation_year, "education": p.education or [], "skills": p.skills or [],
        "experience": p.experience or [], "projects": p.projects or [], "certifications": p.certifications or [],
        "linkedinUrl": p.linkedin_url, "githubUrl": p.github_url, "portfolioUrl": p.portfolio_url,
    })


def resume_out(r: Resume | None) -> ResumeOut | None:
    if r is None:
        return None
    return ResumeOut(id=str(r.id), file_name=r.original_filename, file_size=r.file_size, mime_type=r.file_type,
                     uploaded_at=r.uploaded_at, download_url=None, parse_status=r.parse_status)


def company_out(c: Company) -> CompanyOut:
    return CompanyOut(id=str(c.id), name=c.company_name, logo_url=public_url(c.logo), description=c.description or "",
                      website=c.website, location=c.location, industry=c.industry, size=c.size)


def job_out(j: Job, applicants_count: int | None = None, admin: bool = False) -> JobOut:
    return JobOut(
        id=str(j.id), title=j.title, company_id=str(j.company_id), company_name=j.company.company_name,
        company_logo_url=public_url(j.company.logo), location=j.location, employment_type=j.employment_type,
        experience_level=j.experience_level, experience_required=j.experience_required or "",
        education_requirements=j.education_requirements or "", description=j.description,
        required_skills=j.required_skills or [], preferred_skills=j.preferred_skills or [],
        salary_min=j.salary_min, salary_max=j.salary_max, openings=j.openings, deadline=j.application_deadline.isoformat(),
        posted_at=j.created_at, is_active=j.is_active, applicants_count=applicants_count,
        is_flagged=j.is_flagged if admin else None, flag_reason=j.flag_reason if admin else None,
    )


def application_out(a: Application) -> ApplicationOut:
    return ApplicationOut(
        id=str(a.id), job_id=str(a.job_id), job_title=a.job.title, company_name=a.job.company.company_name, location=a.job.location,
        applied_at=a.applied_at, status=a.application_status,
        history=[ApplicationEventOut(status=e.status, at=e.created_at, note=e.note) for e in a.events],
    )


def screening_status_of(a: Application) -> str:
    return a.screening.screening_status if a.screening else "NOT_SCREENED"


def applicant_out(a: Application) -> ApplicantOut:
    user = a.candidate.user
    score = a.screening.overall_score if a.screening and a.screening.screening_status == "COMPLETED" else None
    return ApplicantOut(
        application_id=str(a.id), job_id=str(a.job_id), job_title=a.job.title, candidate_id=str(a.candidate_id),
        candidate_name=user.full_name, email=user.email, avatar_url=public_url(user.avatar_url), applied_at=a.applied_at,
        resume_status=a.resume.parse_status if a.resume else "MISSING", screening_status=screening_status_of(a),
        ai_score=score, status=a.application_status,
    )


def screening_out(r: ScreeningResult, candidate_name: str) -> ScreeningResultOut:
    d = r.details or {}
    return ScreeningResultOut(
        application_id=str(r.application_id), candidate_id=str(r.candidate_id), candidate_name=candidate_name, job_id=str(r.job_id),
        overall_score=r.overall_score or 0.0, skills_score=r.skill_match_score, experience_score=r.experience_score,
        education_score=r.education_score, semantic_score=r.semantic_similarity, matching_skills=r.matching_skills or [],
        missing_skills=r.missing_skills or [], preferred_skills_matched=r.preferred_skills_matched or [],
        strengths=r.strengths or [], verification_areas=r.areas_to_verify or [], extraction_warnings=r.extraction_warnings or [],
        summary=r.screening_summary, embedding_backend=d.get("embeddingBackend"), weights_used=d.get("weightsUsed"),
        generated_at=r.created_at,
    )


PROFILE_FIELDS_FOR_COMPLETION = 16


def profile_completion(p: CandidateProfile, has_resume: bool) -> int:
    """Same 16-point checklist as the frontend's calcProfileCompletion (a UI metric, not an AI score)."""
    checks = [
        bool(p.user.full_name), bool(p.user.email), bool(p.phone), bool(p.location), bool(p.user.avatar_url),
        bool(p.college), bool(p.degree), bool(p.graduation_year), bool(p.skills), bool(p.experience), bool(p.projects),
        bool(p.certifications), bool(p.linkedin_url), bool(p.github_url), bool(p.portfolio_url), has_resume,
    ]
    return round(sum(checks) / len(checks) * 100)
