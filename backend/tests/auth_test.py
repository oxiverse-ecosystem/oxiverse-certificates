"""Phase 5: Supabase Auth verification test.

We cannot use the real Supabase project's JWT secret here, so we prove the
verification CODE PATH with a locally-issued HS256 JWT (same algorithm/claims
Supabase emits). We set supabase_jwt_secret to a known test secret, mint a token
with `sub` + `email`, and assert get_current_user resolves it to the right
profile; a wrong-secret token and a tampered token must be rejected (401).

Run:  python tests/auth_test.py
"""
import os
import sys

# Isolated SQLite for the test DB.
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_auth.db")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jwt
from fastapi.testclient import TestClient

from app.main import app
from app.db import init_db, SessionLocal
from app import models
from app.auth_supabase import settings, get_current_user, _verify_jwt

TEST_SECRET = "test-supabase-jwt-secret-not-real"
DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "test_auth.db")
if os.path.exists(DB):
    os.remove(DB)
init_db()

# Point the auth module at our test secret (bypass .env for the test).
settings.supabase_jwt_secret = TEST_SECRET
# Allowlist the test admin email so require_admin accepts its JWT.
settings.admin_allowlist = ["usr_auth@oxiverse.com"]


def make_admin_jwt(email: str = "usr_auth@oxiverse.com") -> str:
    return jwt.encode(
        {"sub": "auth-test-uuid", "email": email, "role": "authenticated"},
        TEST_SECRET,
        algorithm="HS256",
    )


def test_jwt_admin_access():
    """require_admin must accept a valid allowlisted Supabase JWT (not just the dev token)."""
    client = TestClient(app)
    r = client.get("/admin/certificates", headers={"Authorization": f"Bearer {make_admin_jwt()}"})
    assert r.status_code in (200, 200), r.status_code
    r_bad = client.get(
        "/admin/certificates",
        headers={"Authorization": f"Bearer {make_admin_jwt('intruder@evil.com')}"},
    )
    assert r_bad.status_code in (401, 403), r_bad.status_code
    return True

passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name}  {extra}")


def make_token(sub, email="holder@example.com", secret=TEST_SECRET):
    return jwt.encode({"sub": sub, "email": email, "aud": "authenticated"}, secret, algorithm="HS256")


print("== seed a profile with a real uuid-style id ==")
AUTH_ID = "11111111-1111-4111-8111-111111111111"
db = SessionLocal()
db.add(models.Profile(id=AUTH_ID, recipient_user_id="usr_auth", display_name="Auth User"))
db.commit()
db.close()

print("== valid token resolves to profile ==")
tok = make_token(AUTH_ID)
creds = type("C", (), {"credentials": tok})()
user = get_current_user(creds, SessionLocal())
check("user_id == AUTH_ID", user.user_id == AUTH_ID, user.user_id)
check("recipient_user_id == usr_auth", user.recipient_user_id == "usr_auth", user.recipient_user_id)

print("== wrong-secret token rejected ==")
bad = make_token(AUTH_ID, secret="wrong-secret")
try:
    _verify_jwt(bad)
    check("wrong secret rejected", False, "accepted!")
except Exception:
    check("wrong secret rejected", True)

print("== tampered token rejected ==")
tampered = make_token(AUTH_ID) + "x"
try:
    _verify_jwt(tampered)
    check("tampered token rejected", False, "accepted!")
except Exception:
    check("tampered token rejected", True)

print("== token with no sub rejected ==")
nosub = jwt.encode({"email": "x"}, TEST_SECRET, algorithm="HS256")
try:
    _verify_jwt(nosub)
    check("no-sub rejected", False, "accepted!")
except Exception:
    check("no-sub rejected", True)

print("== HTTP: /auth/me accepts valid Bearer, rejects missing ==")
client = TestClient(app)
r200 = client.get("/auth/me", headers={"Authorization": f"Bearer {make_token(AUTH_ID)}"})
check("/auth/me 200 with valid token", r200.status_code == 200, r200.text[:120])
check("/auth/me returns recipient_user_id", r200.status_code == 200 and r200.json().get("recipient_user_id") == "usr_auth")
r401 = client.get("/auth/me")
check("/auth/me 401 without token", r401.status_code == 401, r401.status_code)

print("== HTTP: /auth/signup allowlist enforced ==")
# auth_test sets supabase_jwt_secret so auth_enabled() may be True; the allowlist
# check runs before any Supabase client creation, so it gates regardless.
r_intruder = client.post(
    "/auth/signup",
    json={"email": "intruder@evil.com", "password": "xK8m2!vQpL9@zT3w", "recipient_user_id": "usr_x", "display_name": "x"},
)
check("non-allowlisted signup blocked (403)", r_intruder.status_code == 403, r_intruder.status_code)
r_allow = client.post(
    "/auth/signup",
    json={"email": "usr_auth@oxiverse.com", "password": "xK8m2!vQpL9@zT3w", "recipient_user_id": "usr_x", "display_name": "x"},
)
check("allowlisted signup NOT blocked by allowlist (not 403)", r_allow.status_code != 403, r_allow.status_code)

print("== JWT admin access (allowlisted Supabase JWT accepted) ==")
try:
    test_jwt_admin_access()
    check("allowlisted Supabase JWT reaches admin endpoint", True)
except Exception as e:
    check("allowlisted Supabase JWT reaches admin endpoint", False, str(e))

print(f"\n==== PHASE5 AUTH RESULT: {passed} passed, {failed} failed ====")
sys.exit(1 if failed else 0)
