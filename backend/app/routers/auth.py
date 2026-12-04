from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Request, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.deps import DB, CurrentUser
from app.core.errors import ApiError
from app.core.ratelimit import limiter
from app.core.security import create_access_token, hash_password, hash_token, needs_rehash, new_reset_token, verify_password
from app.models import CandidateProfile, Company, PasswordResetToken, RecruiterProfile, User
from app.schemas.auth import AuthResponse, ForgotPasswordIn, LoginIn, RegisterIn, ResetPasswordIn, UserOut
from app.schemas.common import Message
from app.services.serializers import user_out

router = APIRouter(prefix="/api/auth", tags=["auth"])
log = logging.getLogger("app.auth")


def set_session_cookie(response: Response, user: User) -> None:
    s = get_settings()
    response.set_cookie(s.cookie_name, create_access_token(user.id, user.role), max_age=s.access_token_expire_minutes * 60,
                        httponly=True, secure=s.cookie_secure, samesite=s.cookie_samesite, path="/")


@router.post("/register", response_model=AuthResponse, status_code=201)
@limiter.limit("10/minute")
def register(request: Request, body: RegisterIn, response: Response, db: DB):
    if db.scalar(select(User.id).where(func.lower(User.email) == body.email)):
        raise ApiError(409, "An account with this email already exists.")
    user = User(full_name=body.name, email=body.email, hashed_password=hash_password(body.password), role=body.role)
    db.add(user)
    try:
        db.flush()
        if body.role == "CANDIDATE":
            db.add(CandidateProfile(user_id=user.id))
        else:
            company = None
            if body.company_name:
                company = Company(company_name=body.company_name)
                db.add(company)
                db.flush()
            db.add(RecruiterProfile(user_id=user.id, company_id=company.id if company else None))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "An account with this email already exists.")
    set_session_cookie(response, user)
    return AuthResponse(user=user_out(user))


@router.post("/login", response_model=AuthResponse)
@limiter.limit("10/minute")
def login(request: Request, body: LoginIn, response: Response, db: DB):
    user = db.scalar(select(User).where(func.lower(User.email) == body.email))
    ok = verify_password(body.password, user.hashed_password if user else None)
    if not user or not ok:
        raise ApiError(401, "Invalid email or password.")
    if not user.is_active:
        raise ApiError(403, "Your account has been deactivated. Contact support.")
    if needs_rehash(user.hashed_password):
        user.hashed_password = hash_password(body.password)
    user.last_active_at = datetime.now(timezone.utc)
    db.commit()
    set_session_cookie(response, user)
    return AuthResponse(user=user_out(user))


@router.post("/logout", status_code=204)
def logout(response: Response):
    s = get_settings()
    response.delete_cookie(s.cookie_name, path="/", httponly=True, secure=s.cookie_secure, samesite=s.cookie_samesite)
    response.status_code = 204
    return response


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user_out(user)


@router.post("/forgot-password", response_model=Message)
@limiter.limit("5/minute")
def forgot_password(request: Request, body: ForgotPasswordIn, db: DB):
    generic = Message(detail="If an account exists for that email, a reset link has been sent.")
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    if user and user.is_active:
        raw, hashed = new_reset_token()
        db.add(PasswordResetToken(user_id=user.id, token_hash=hashed, expires_at=datetime.now(timezone.utc) + timedelta(minutes=30)))
        db.commit()
        # No mail server is configured in this project: the link is written to the server log (development only).
        # Replace with an e-mail sender for production. The token is never returned in the API response.
        if not get_settings().is_production:
            log.warning("PASSWORD RESET LINK for %s: %s/reset-password?token=%s", user.email, get_settings().frontend_url, raw)
    return generic  # identical response whether or not the account exists


@router.post("/reset-password", response_model=Message)
@limiter.limit("10/minute")
def reset_password(request: Request, body: ResetPasswordIn, db: DB):
    tok = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(body.token)))
    now = datetime.now(timezone.utc)
    if not tok or tok.used_at or tok.expires_at < now:
        raise ApiError(400, "This reset link is invalid or has expired.")
    user = db.get(User, tok.user_id)
    user.hashed_password = hash_password(body.password)
    tok.used_at = now
    db.commit()
    return Message(detail="Password updated. You can now sign in.")
