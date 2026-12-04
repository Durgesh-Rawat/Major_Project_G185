"""Delete ALL data (users, jobs, applications, resumes, screening results, notifications...) and uploaded files.

The database SCHEMA (tables, migrations) is kept, so the app starts completely empty.

    python -m scripts.reset_data            # asks you to type RESET
    python -m scripts.reset_data --yes      # no prompt

Afterwards create your own admin:  python -m scripts.create_admin --email you@example.com --name "Your Name"
"""
import argparse
import sys

from sqlalchemy import text

from app.core.config import get_settings
from app.database.session import get_engine


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    ap.add_argument("--allow-production", action="store_true")
    args = ap.parse_args()
    s = get_settings()
    if s.is_production and not args.allow_production:
        print("Refusing to wipe a production database (use --allow-production if you really mean it).", file=sys.stderr)
        return 2
    db_name = s.database_url.rsplit("/", 1)[-1].split("?")[0]
    if not args.yes:
        print(f"This permanently deletes ALL data in database '{db_name}' and all files in {s.upload_path}.")
        if input("Type RESET to continue: ").strip() != "RESET":
            print("Cancelled.")
            return 1
    with get_engine().begin() as c:
        c.execute(text("TRUNCATE users, companies, contact_messages RESTART IDENTITY CASCADE"))
    removed = 0
    for sub in ("resumes", "media"):
        folder = s.upload_path / sub
        if folder.is_dir():
            for f in folder.iterdir():
                if f.is_file() and f.name != ".gitkeep":
                    f.unlink()
                    removed += 1
    print(f"Done: all tables emptied, {removed} uploaded file(s) deleted. The app is now empty.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())