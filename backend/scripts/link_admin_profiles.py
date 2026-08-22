"""One-shot: ensure the 3 allowlisted admins have a linked Oxiverse Profile row.

The create_admin_users.py script created the Supabase auth.users but did not
insert a Profile (get_current_user / RLS require one). This links auth.users.id
-> profiles.id so /auth/me and holder flows resolve. Idempotent.
"""
from __future__ import annotations

import os
import sys

import requests

from app.config import settings
from app.db import SessionLocal, init_db
from app import models

URL = settings.supabase_url.rstrip("/")
SVC = settings.supabase_service_role_key
HEADERS = {"Authorization": f"Bearer {SVC}", "apikey": SVC, "Content-Type": "application/json"}

ALLOWED = ["prasanna@oxiverse.com", "likhith@oxiverse.com", "niranjan@oxiverse.com"]


def list_users() -> list[dict]:
    # GoTrue paginates; pull a page large enough for 3 users.
    r = requests.get(f"{URL}/auth/v1/admin/users?per_page=100", headers=HEADERS, timeout=30)
    r.raise_for_status()
    data = r.json()
    return data.get("users", [])


def main() -> None:
    init_db()
    users = list_users()
    by_email = {u["email"].lower(): u for u in users}
    db = SessionLocal()
    try:
        for email in ALLOWED:
            u = by_email.get(email.lower())
            if not u:
                print(f"  MISSING auth user: {email}")
                continue
            auth_id = u["id"]
            existing = db.query(models.Profile).filter_by(id=auth_id).first()
            if existing:
                print(f"  OK (exists)  {email}")
                continue
            db.add(
                models.Profile(
                    id=auth_id,
                    recipient_user_id=f"usr_{email.split('@')[0]}",
                    display_name=email.split("@")[0].title(),
                )
            )
            print(f"  CREATED profile for {email} (auth_id={auth_id[:8]}…)")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    main()
