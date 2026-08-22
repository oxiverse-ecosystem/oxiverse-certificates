"""One-shot: create the closed admin allowlist in Supabase.

Creates exactly the 3 allowed admin users via the GoTrue ADMIN API (service_role
key). Public signup should ALSO be disabled in the Supabase dashboard
(Authentication -> Providers -> Email -> off "Allow new users to sign up") so
nobody else can self-register. This script is defense-in-depth only; the
dashboard toggle is the real gate.

Passwords are written to backend/secrets/initial_admin_passwords.txt (gitignored)
and printed once. Never commit them.
"""
from __future__ import annotations

import os
import secrets
import string
import sys

import requests

from app.config import settings

URL = settings.supabase_url.rstrip("/")
SVC = settings.supabase_service_role_key
if not SVC:
    print("SUPABASE_SERVICE_ROLE_KEY missing — cannot create users")
    sys.exit(1)

ALLOWED = [
    "prasanna@oxiverse.com",
    "likhith@oxiverse.com",
    "niranjan@oxiverse.com",
]

HEADERS = {
    "Authorization": f"Bearer {SVC}",
    "apikey": SVC,
    "Content-Type": "application/json",
}


def gen_pw() -> str:
    alphabet = string.ascii_letters + string.digits + "!@#%^&*-_=+"
    return "".join(secrets.choice(alphabet) for _ in range(24))


out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "secrets", "initial_admin_passwords.txt")
os.makedirs(os.path.dirname(out_path), exist_ok=True)

lines = []
for email in ALLOWED:
    pw = gen_pw()
    body = {
        "email": email,
        "password": pw,
        "email_confirm": True,
        "user_metadata": {"role": "admin"},
    }
    r = requests.post(f"{URL}/auth/v1/admin/users", headers=HEADERS, json=body, timeout=30)
    if r.status_code in (200, 201):
        print(f"  CREATED  {email}")
        lines.append(f"{email}   {pw}")
    elif r.status_code == 422 and "already exists" in r.text.lower():
        print(f"  EXISTS   {email} (left password unchanged)")
    else:
        print(f"  ERROR    {email}: {r.status_code} {r.text[:300]}")
        lines.append(f"{email}   <FAILED to create — see logs>")

with open(out_path, "w", encoding="utf-8") as f:
    f.write("# Oxiverse initial admin passwords (gitignored). Change after first login.\n")
    f.write("\n".join(lines) + "\n")

print(f"\nPasswords saved to: {out_path}")
print("=" * 60)
for l in lines:
    print(l)
