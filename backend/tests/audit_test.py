"""Step 5: audit logging + revocation history test.

Asserts that sensitive operations create AuditEvent rows (no unnecessary PII),
including the newly-added credential.downloaded event on downloads.
Run:  python tests/audit_test.py
"""
import os
import sys

# Tests run on an isolated SQLite DB regardless of backend/.env (which may point
# at the production Supabase instance). Set before importing the app.
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_oxiverse.db")

# Neutralize Supabase Auth for the PoC-mode test paths (auth_enabled() == False).
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings as _settings

_settings.supabase_url = ""
_settings.supabase_jwt_secret = ""

from fastapi.testclient import TestClient

from app.main import app
from app.db import init_db, SessionLocal
from app import models

ADMIN = {"Authorization": "Bearer dev-admin-token-change-me"}

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "oxiverse_certs.db")
if os.path.exists(DB):
    os.remove(DB)
init_db()
client = TestClient(app)

passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name}  {extra}")


print("== issue -> audit certificate.issued ==")
r = client.post(
    "/admin/certificates",
    headers=ADMIN,
    json={"recipient_id": "usr_audit", "recipient_name": "Audit User", "certificate_type": "participation", "achievement": {"title": "X"}},
)
cid = r.json()["certificate_id"]
db = SessionLocal()
issued = db.query(models.AuditEvent).filter_by(action="certificate.issued", certificate_id=cid).count()
# PII check: detail must NOT contain the recipient's name in plaintext-sensitive form? We store recipient id only.
det = db.query(models.AuditEvent).filter_by(action="certificate.issued", certificate_id=cid).first()
db.close()
check("certificate.issued audit row", issued == 1, f"count={issued}")
check("issued detail has no email/PII leak", "recipient" in (det.detail if det else "") and "@" not in (det.detail if det else ""))

print("== revoke -> audit certificate.revoked ==")
client.post(f"/admin/certificates/{cid}/revoke", headers=ADMIN, json={"reason": "test"})
db = SessionLocal()
rev = db.query(models.AuditEvent).filter_by(action="certificate.revoked", certificate_id=cid).count()
db.close()
check("certificate.revoked audit row", rev == 1, f"count={rev}")

print("== download PDF -> audit credential.downloaded ==")
tok = "dev-admin-token-change-me"
client.get(f"/admin/certificates/{cid}/download.pdf?token={tok}")
db = SessionLocal()
dl = db.query(models.AuditEvent).filter_by(action="credential.downloaded", certificate_id=cid).count()
db.close()
check("credential.downloaded audit row", dl >= 1, f"count={dl}")

print("== admin/audit endpoint lists events ==")
a = client.get("/admin/audit", headers=ADMIN)
check("admin/audit 200", a.status_code == 200, a.text[:120])
if a.status_code == 200:
    body = a.json()
    check("audit list non-empty", len(body) >= 3, f"len={len(body)}")
    check("audit entries carry action+created_at", all("action" in e and "created_at" in e for e in body[:1]), body[:1])

print(f"\n==== AUDIT RESULT: {passed} passed, {failed} failed ====")
sys.exit(1 if failed else 0)
