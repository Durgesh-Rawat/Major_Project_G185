from fastapi import APIRouter, Request

from app.core.deps import DB
from app.core.ratelimit import limiter
from app.models import ContactMessage
from app.schemas.common import Message
from app.schemas.misc import ContactIn

router = APIRouter(prefix="/api", tags=["public"])


@router.post("/contact", response_model=Message, status_code=201)
@limiter.limit("5/minute")
def contact(request: Request, body: ContactIn, db: DB):
    db.add(ContactMessage(name=body.name, email=body.email, subject=body.subject, message=body.message))
    db.commit()
    return Message(detail="Thanks! Your message has been received.")
