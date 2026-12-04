from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models import CandidateProfile, RecruiterProfile, User

DB = Annotated[Session, Depends(get_db)]


def get_current_user(request: Request, db: DB) -> User:
    s = get_settings()
    token = request.cookies.get(s.cookie_name)
    if not token:
        raise ApiError(401, "Not authenticated.")
    payload = decode_access_token(token)
    if not payload:
        raise ApiError(401, "Session expired. Please sign in again.")
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise ApiError(401, "Account is unavailable.")
    now = datetime.now(timezone.utc)
    if not user.last_active_at or now - user.last_active_at > timedelta(minutes=5):  # cheap "last seen" tracking
        user.last_active_at = now
        db.commit()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: str):
    def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise ApiError(403, "You do not have permission to perform this action.")
        return user

    return checker


CandidateUser = Annotated[User, Depends(require_roles("CANDIDATE"))]
RecruiterUser = Annotated[User, Depends(require_roles("RECRUITER"))]
AdminUser = Annotated[User, Depends(require_roles("ADMIN"))]


def candidate_profile_of(user: CandidateUser, db: DB) -> CandidateProfile:
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if not profile:  # defensive: registration always creates one
        profile = CandidateProfile(user_id=user.id)
        db.add(profile)
        db.flush()
    return profile


def recruiter_profile_of(user: RecruiterUser, db: DB) -> RecruiterProfile:
    profile = db.scalar(select(RecruiterProfile).where(RecruiterProfile.user_id == user.id))
    if not profile:
        profile = RecruiterProfile(user_id=user.id)
        db.add(profile)
        db.flush()
    return profile


CandidateCtx = Annotated[CandidateProfile, Depends(candidate_profile_of)]
RecruiterCtx = Annotated[RecruiterProfile, Depends(recruiter_profile_of)]
