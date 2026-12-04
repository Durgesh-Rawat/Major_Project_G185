from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, literal_column, or_, select
from sqlalchemy.orm import joinedload

from app.core.deps import DB, AdminUser
from app.core.errors import ApiError
from app.models import Application, Job, ScreeningResult, User
from app.routers.jobs import SORTS
from app.schemas.common import Paginated
from app.schemas.job import JobOut, ModerationIn
from app.schemas.misc import (AdminActivityPoint, AdminAnalyticsOut, AdminDashboardOut, AdminStatusIn, AdminTotals, AdminUserOut,
                              RegistrationPoint, StatusCount)
from app.schemas.recruiter import TimePointOut
from app.services.serializers import job_out
from app.utils.pagination import Pager, paginate

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _user_out(u: User) -> AdminUserOut:
    return AdminUserOut(id=str(u.id), name=u.full_name, email=u.email, role=u.role, is_active=u.is_active, created_at=u.created_at, last_active_at=u.last_active_at)


def _month_starts(n: int) -> list[datetime]:
    now = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    out = []
    y, m = now.year, now.month
    for _ in range(n):
        out.append(now.replace(year=y, month=m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return list(reversed(out))


def _by_month(db, col, months, *where) -> dict[datetime, int]:
    rows = db.execute(select(func.date_trunc("month", col), func.count()).where(col >= months[0], *where).group_by(literal_column("1"))).all()
    return {r[0].astimezone(timezone.utc).replace(tzinfo=timezone.utc): r[1] for r in rows}


@router.get("/dashboard", response_model=AdminDashboardOut)
def dashboard(user: AdminUser, db: DB):
    cnt = lambda stmt: db.scalar(stmt) or 0  # noqa: E731
    totals = AdminTotals(
        users=cnt(select(func.count(User.id)).where(User.role != "ADMIN")), candidates=cnt(select(func.count(User.id)).where(User.role == "CANDIDATE")),
        recruiters=cnt(select(func.count(User.id)).where(User.role == "RECRUITER")), jobs=cnt(select(func.count(Job.id))), applications=cnt(select(func.count(Application.id))))
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(days=7 * 7 + today.weekday())
    weeks = [start + timedelta(days=7 * i) for i in range(8)]
    def bucket(col, *where):
        rows = db.execute(select(func.date_trunc("week", col), func.count()).where(col >= weeks[0], *where).group_by(literal_column("1"))).all()
        return {r[0].astimezone(timezone.utc).date(): r[1] for r in rows}
    u, a = bucket(User.created_at, User.role != "ADMIN"), bucket(Application.applied_at)
    return AdminDashboardOut(totals=totals, activity=[AdminActivityPoint(label=w.strftime("%d %b"), users=u.get(w.date(), 0), applications=a.get(w.date(), 0)) for w in weeks])


@router.get("/users", response_model=Paginated[AdminUserOut])
def users(user: AdminUser, db: DB, pager: Pager, q: str | None = None, role: str | None = None, is_active: Annotated[bool | None, Query(alias="isActive")] = None):
    stmt = select(User).where(User.role != "ADMIN")
    if q:
        stmt = stmt.where(or_(User.full_name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")))
    if role in ("CANDIDATE", "RECRUITER"):
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    rows, total = paginate(db, stmt.order_by(User.created_at.desc(), User.id.desc()), pager)
    return Paginated[AdminUserOut](items=[_user_out(r[0]) for r in rows], total=total, page=pager.page, page_size=pager.page_size)


@router.patch("/users/{user_id}/status", response_model=AdminUserOut)
def set_user_status(user_id: int, body: AdminStatusIn, admin: AdminUser, db: DB):
    u = db.get(User, user_id)
    if not u or u.role == "ADMIN":
        raise ApiError(404, "User not found.")
    u.is_active = body.is_active
    db.commit()
    return _user_out(u)


@router.get("/jobs", response_model=Paginated[JobOut])
def jobs(user: AdminUser, db: DB, pager: Pager, q: str | None = None, is_active: Annotated[bool | None, Query(alias="isActive")] = None,
         employment_type: Annotated[str | None, Query(alias="employmentType")] = None, flagged_only: Annotated[bool | None, Query(alias="flaggedOnly")] = None, sort: str = "newest"):
    counts = select(Application.job_id, func.count(Application.id).label("n")).group_by(Application.job_id).subquery()
    stmt = select(Job, func.coalesce(counts.c.n, 0)).outerjoin(counts, counts.c.job_id == Job.id).options(joinedload(Job.company))
    if q:
        stmt = stmt.where(or_(Job.title.ilike(f"%{q}%"), Job.location.ilike(f"%{q}%")))
    if is_active is not None:
        stmt = stmt.where(Job.is_active.is_(is_active))
    if employment_type:
        stmt = stmt.where(Job.employment_type == employment_type)
    if flagged_only:
        stmt = stmt.where(Job.is_flagged.is_(True))
    rows, total = paginate(db, stmt.order_by(*SORTS.get(sort, SORTS["newest"])), pager)
    return Paginated[JobOut](items=[job_out(j, n, admin=True) for j, n in rows], total=total, page=pager.page, page_size=pager.page_size)


@router.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, user: AdminUser, db: DB):
    job = db.get(Job, job_id)
    if not job:
        raise ApiError(404, "Job not found.")
    db.delete(job)
    db.commit()


@router.post("/jobs/{job_id}/moderation", status_code=204)
def moderate(job_id: int, body: ModerationIn, user: AdminUser, db: DB):
    job = db.get(Job, job_id)
    if not job:
        raise ApiError(404, "Job not found.")
    job.is_flagged, job.flag_reason = False, None
    db.commit()


@router.get("/analytics", response_model=AdminAnalyticsOut)
def analytics(user: AdminUser, db: DB):
    months = _month_starts(6)
    cand, rec = _by_month(db, User.created_at, months, User.role == "CANDIDATE"), _by_month(db, User.created_at, months, User.role == "RECRUITER")
    posts = _by_month(db, Job.created_at, months)
    scr = _by_month(db, ScreeningResult.created_at, months, ScreeningResult.screening_status == "COMPLETED")
    labels = {"APPLIED": "Applied", "UNDER_REVIEW": "Under review", "SHORTLISTED": "Shortlisted", "INTERVIEW": "Interview", "SELECTED": "Selected", "REJECTED": "Rejected"}
    by_status = dict(db.execute(select(Application.application_status, func.count()).group_by(literal_column("1"))).all())
    return AdminAnalyticsOut(
        registrations=[RegistrationPoint(label=m.strftime("%b"), candidates=cand.get(m, 0), recruiters=rec.get(m, 0)) for m in months],
        job_postings=[TimePointOut(label=m.strftime("%b"), value=posts.get(m, 0)) for m in months],
        application_stats=[StatusCount(status=l, count=by_status.get(k, 0)) for k, l in labels.items()],
        screening_activity=[TimePointOut(label=m.strftime("%b"), value=scr.get(m, 0)) for m in months])
