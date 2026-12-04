from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select, update

from app.core.deps import DB, CurrentUser
from app.core.errors import ApiError
from app.models import Notification
from app.schemas.misc import NotificationOut

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _out(n: Notification) -> NotificationOut:
    return NotificationOut(id=str(n.id), type=n.notification_type, title=n.title, message=n.message, created_at=n.created_at, is_read=n.is_read, href=n.href)


@router.get("", response_model=list[NotificationOut])
def list_notifications(user: CurrentUser, db: DB, limit: int = 50):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc(), Notification.id.desc()).limit(max(1, min(limit, 200))))
    return [_out(n) for n in rows]


# the contract allows POST (used by the frontend) and PATCH
@router.api_route("/read-all", methods=["POST", "PATCH"], status_code=204)
def read_all(user: CurrentUser, db: DB):
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.is_read.is_(False)).values(is_read=True))
    db.commit()


@router.api_route("/{notification_id}/read", methods=["POST", "PATCH"], status_code=204)
def mark_read(notification_id: int, user: CurrentUser, db: DB):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise ApiError(404, "Notification not found.")
    n.is_read = True
    db.commit()
