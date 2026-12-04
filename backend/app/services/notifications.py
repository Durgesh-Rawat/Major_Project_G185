from sqlalchemy.orm import Session

from app.models import Notification


def notify(db: Session, user_id: int, ntype: str, title: str, message: str, href: str | None = None) -> None:
    db.add(Notification(user_id=user_id, notification_type=ntype, title=title, message=message, href=href))
