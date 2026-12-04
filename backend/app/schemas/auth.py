from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field, field_validator

from .common import CamelModel

Role = Literal["CANDIDATE", "RECRUITER", "ADMIN"]


class UserOut(CamelModel):
    id: str
    name: str
    email: str
    role: Role
    avatar_url: str | None = None
    is_active: bool
    created_at: datetime


class AuthResponse(CamelModel):
    user: UserOut


def _strong(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters.")
    if len(v) > 128:
        raise ValueError("Password is too long.")
    if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
        raise ValueError("Password must contain letters and numbers.")
    return v


class RegisterIn(CamelModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str
    role: Literal["CANDIDATE", "RECRUITER"]
    company_name: str | None = Field(default=None, max_length=160)

    _pw = field_validator("password")(_strong)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.lower()


class LoginIn(CamelModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.lower()


class ForgotPasswordIn(CamelModel):
    email: EmailStr


class ResetPasswordIn(CamelModel):
    token: str = Field(min_length=10, max_length=200)
    password: str

    _pw = field_validator("password")(_strong)
