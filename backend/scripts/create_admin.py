"""Create the first admin account (there is no public admin registration).

    ADMIN_PASSWORD='...' python -m scripts.create_admin --email you@example.com --name "Your Name"

If ADMIN_PASSWORD is not set you are prompted (input hidden). Safe to re-run: an existing admin is left unchanged.
"""
import argparse
import getpass
import os
import sys

from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.security import hash_password
from app.database.session import SessionLocal
from app.models import User


def main() -> int:
    s = get_settings()
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", default=os.getenv("ADMIN_EMAIL"))
    ap.add_argument("--name", default=os.getenv("ADMIN_NAME", "Platform Admin"))
    args = ap.parse_args()
    if not args.email:
        print("Provide --email or ADMIN_EMAIL", file=sys.stderr)
        return 2
    password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    if len(password) < 10 or not any(c.isdigit() for c in password) or not any(c.isalpha() for c in password):
        print("Password must be at least 10 characters and contain letters and numbers.", file=sys.stderr)
        return 2
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(func.lower(User.email) == args.email.lower()))
        if existing:
            print(f"A user with e-mail {args.email} already exists (role {existing.role}); nothing changed.")
            return 0
        db.add(User(full_name=args.name, email=args.email.lower(), hashed_password=hash_password(password), role="ADMIN"))
        db.commit()
    print(f"Admin {args.email} created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
