from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base

NOTIFICATION_TYPES = ("APPLICATION_UPDATE", "SHORTLISTED", "INTERVIEW", "NEW_APPLICANT", "SCREENING_COMPLETE", "SYSTEM")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("notification_type in ('APPLICATION_UPDATE','SHORTLISTED','INTERVIEW','NEW_APPLICANT','SCREENING_COMPLETE','SYSTEM')", name="ck_notification_type"),
        Index("ix_notifications_user_read", "user_id", "is_read", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    notification_type: Mapped[str] = mapped_column(String(30))
    href: Mapped[str | None] = mapped_column(String(300))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ContactMessage(Base):
    __tablename__ = "contact_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
