"""End-to-end verification of the Oxiverse Certificates engine.

Run:  python tests/e2e.py
This exercises: issuance, cryptographic signing, public verification,
tamper detection, revocation, RLS holder scoping, and artifact generation.
"""
import io
import json
import os
import sys

# Tests run on an isolated SQLite DB regardless of backend/.env (which may point
# at the production Supabase instance). Set before importing the app.
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_oxiverse.db")

# Neutralize Supabase Auth for the PoC-mode test paths so holder endpoints don't
# require a real JWT (auth_enabled() == False). auth_test.py sets the secret
# deliberately to exercise the JWT path instead.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings as _settings

_settings.supabase_url = ""
_settings.supabase_jwt_secret = ""

# Ensure backend package importable
from fastapi.testclient import TestClient

from app.main import app
from app.db import init_db, SessionLocal
from app import models

ADMIN = {"Authorization": "Bearer dev-admin-token-change-me"}

# Fresh DB each run (must match the DATABASE_URL set above)
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "test_oxiverse.db")
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

init_db()
client = TestClient(app)

passed = 0
failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name}  {extra}")


print("== 1. Issue a certificate (admin) ==")
resp = client.post(
    "/admin/certificates",
    headers=ADMIN,
    json={
        "recipient_id": "usr_7H2K9Q",
        "recipient_name": "Rahul Kumar",
        "certificate_type": "intern-participation",
        "achievement": {
            "type": "Training",
            "title": "Pre-Operator Training & Validation",
            "description": "Completed Oxiverse pre-operator training and validation.",
        },
    },
)
check("issue returns 200", resp.status_code == 200, resp.text)
cid = resp.json().get("certificate_id")
cred_id = resp.json().get("credential_id")
print(f"     certificate_id={cid}  credential_id={cred_id}")
check("certificate_id matches OXI-INT-2026-XXXXXX", bool(cid) and cid.startswith("OXI-INT-2026-"))
check("credential_id is urn:uuid", cred_id.startswith("urn:uuid:"))

print("== 2. Issue without admin token is rejected (RLS/auth boundary) ==")
resp2 = client.post("/admin/certificates", json={"recipient_id": "usr_x", "recipient_name": "X", "certificate_type": "participation", "achievement": {"title": "t"}})
check("no token => 401/403", resp2.status_code in (401, 403), resp2.status_code)

print("== 3. Public verification (scanner path) ==")
v = client.get(f"/c/{cid}")
check("verify returns 200", v.status_code == 200, v.text)
vj = v.json()
check("verification reports ACTIVE", vj["status"] == "ACTIVE", vj)
check("verification reports signature_valid=true", vj["signature_valid"] is True, vj)
check("verification shows recipient name", vj["recipient_name"] == "Rahul Kumar", vj)
check("verification shows achievement title", vj["achievement_title"] == "Pre-Operator Training & Validation", vj)

print("== 4. Signature is real (independent recompute) ==")
db = SessionLocal()
cred_row = db.query(models.Credential).filter_by(certificate_id=cid).first()
vc = json.loads(cred_row.credential_json)
from app.crypto.signer import get_signer, jcs_canonicalize
import base64
signer = get_signer()
claim_set = {k: val for k, val in vc.items() if k != "proof"}
canonical = jcs_canonicalize(claim_set).encode("utf-8")
sig = base64.urlsafe_b64decode(vc["proof"]["proofValue"] + "=" * (-len(vc["proof"]["proofValue"]) % 4))
check("recomputed signature verifies", signer.verify(canonical, sig) is True)
check("proof type is DataIntegrityProof", vc["proof"]["type"] == "DataIntegrityProof", vc["proof"])
check("proof cryptosuite is eddsa-jcs-2022", vc["proof"].get("cryptosuite") == "eddsa-jcs-2022", vc["proof"])
check("issuer is did:key", vc["issuer"]["id"].startswith("did:key:z"), vc["issuer"])
check("recipient id carried (not email)", "usr_7H2K9Q" in vc["credentialSubject"]["id"], vc["credentialSubject"])
db.close()

print("== 5. Tamper detection (edit PDF -> verify server reports mismatch) ==")
# Tamper the stored credential JSON in-memory and re-verify the canonical path.
tampered = json.loads(cred_row.credential_json)
tampered["credentialSubject"]["name"] = "Attacker Name"
from app.services import certificate_service as svc
ok, reason = svc.verify_signature(json.dumps(tampered))
check("tampered credential fails verification", ok is False and reason == "signature mismatch", (ok, reason))

print("== 6. Revocation (certificate kept, status -> REVOKED) ==")
r = client.post(f"/admin/certificates/{cid}/revoke", headers=ADMIN, json={"reason": "policy violation", "actor": "admin"})
check("revoke returns 200", r.status_code == 200, r.text)
v2 = client.get(f"/c/{cid}").json()
check("post-revoke status REVOKED", v2["status"] == "REVOKED", v2)
check("post-revoke shows revoked_at + reason", v2["revoked_at"] is not None and v2["revocation_reason"] == "policy violation", v2)
check("signature still valid after revoke (tamper-evident preserved)", v2["signature_valid"] is True, v2)

print("== 7. RLS: holder sees only their own certs ==")
# Issue a second cert for a DIFFERENT holder.
client.post("/admin/certificates", headers=ADMIN, json={
    "recipient_id": "usr_OTHER1", "recipient_name": "Someone Else",
    "certificate_type": "participation",
    "achievement": {"title": "Other thing"}})
h = client.get("/holder/usr_7H2K9Q/certificates")
check("holder list returns only own cert", h.status_code == 200 and len(h.json()) == 1, h.json())
check("holder list cert id matches", h.json()[0]["certificate_id"] == cid, h.json())

print("== 8. Artifacts: SVG + PDF generated ==")
svg_resp = client.get(f"/admin/certificates/{cid}/download.svg", headers=ADMIN)
pdf_resp = client.get(f"/admin/certificates/{cid}/download.pdf", headers=ADMIN)
cred_resp = client.get(f"/admin/certificates/{cid}/credential", headers=ADMIN)
check("SVG download 200 + xml", svg_resp.status_code == 200 and svg_resp.text.startswith("<?xml"), svg_resp.status_code)
check("PDF download 200 + header", pdf_resp.status_code == 200 and pdf_resp.content[:4] == b"%PDF", (pdf_resp.status_code, pdf_resp.content[:4]))
check("Credential JSON download 200", cred_resp.status_code == 200, cred_resp.status_code)
# Confirm SVG contains the real (substituted) recipient, not a placeholder.
check("SVG has recipient name substituted", "Rahul Kumar" in svg_resp.text and "{{recipient_name}}" not in svg_resp.text, "placeholder leaked")

print("== 9. QR endpoint ==")
qr = client.get(f"/c/{cid}/qr.png")
check("QR png 200 + PNG magic", qr.status_code == 200 and qr.content[:4] == b"\x89PNG", (qr.status_code, qr.content[:4]))

print("== 10. Unknown certificate -> 404 ==")
unk = client.get("/c/OXI-INT-2026-ZZZZZZ")
check("unknown cert 404", unk.status_code == 404, unk.status_code)

print("== 11. Internship fields flow into VC + SVG (no placeholder leak) ==")
intern = client.post("/admin/certificates", headers=ADMIN, json={
    "recipient_id": "usr_intern_e2e",
    "recipient_name": "Intern Person",
    "certificate_type": "internship",
    "achievement": {"type": "Internship", "title": "Pre-Operator Training", "description": "onboarding"},
    "internship": {
        "date_of_joining": "2026-01-05", "date_of_ending": "2026-07-05",
        "duration": "6 months", "mission_given": "Privacy-first indexing",
        "key_contributions": "Crawler health-check", "program": "Intern Participation",
    },
})
check("internship issue 200", intern.status_code == 200, intern.text)
icid = intern.json()["certificate_id"]
icred = client.get(f"/admin/certificates/{icid}/credential", headers=ADMIN).json()
check("VC carries internship block", icred.get("oxiverse", {}).get("internship", {}).get("duration") == "6 months", icred)
isvg = client.get(f"/admin/certificates/{icid}/download.svg", headers=ADMIN).text
check("SVG has no leaked internship placeholders",
      all(p not in isvg for p in ["{{DOJ}}", "{{DOE}}", "{{DURATION}}", "{DURATION}}",
                                  "{{MISSION_GIVEN}}", "{{KEY_CONTRIBUTIONS}}", "{{PROGRAM}}"]), "leak")
check("SVG renders duration value", "6 months" in isvg, "duration missing")

print("== 12. Delete intern cascades to certificates + signed credentials ==")
# Create an intern profile + two certificates, then delete the intern and assert
# that BOTH the profile and every cert/credential row are gone.
import secrets as _secrets
_del_uid = f"usr_del_{_secrets.token_hex(4)}"
db = SessionLocal()
db.add(models.Profile(id=_del_uid, recipient_user_id=_del_uid, display_name="Delete Me"))
db.commit()
db.close()
for k in range(2):
    ci = client.post("/admin/certificates", headers=ADMIN, json={
        "recipient_id": _del_uid, "recipient_name": "Delete Me",
        "certificate_type": "participation",
        "achievement": {"title": f"Cert {k}"}})
    check(f"seed cert {k} 200", ci.status_code == 200, ci.text)
before = client.get(f"/holder/{_del_uid}/certificates")
check("two certs before delete", before.status_code == 200 and len(before.json()) == 2, before.json())

d = client.delete(f"/admin/interns/{_del_uid}", headers=ADMIN)
check("delete intern 200", d.status_code == 200, d.text)
check("delete reports 2 certs removed", d.json().get("certificates_deleted") == 2, d.json())

# Profile gone.
db = SessionLocal()
prof = db.query(models.Profile).filter_by(recipient_user_id=_del_uid).first()
check("profile deleted", prof is None, prof)
# Certificates gone.
certs = db.query(models.Certificate).filter_by(recipient_user_id=_del_uid).all()
creds = db.query(models.Credential).join(models.Certificate, models.Credential.certificate_id == models.Certificate.certificate_id).filter(models.Certificate.recipient_user_id == _del_uid).all()
db.close()
check("certificate rows deleted", len(certs) == 0, len(certs))
check("credential rows deleted", len(creds) == 0, len(creds))

# Public verify now 404s (source of truth removed).
vdel = client.get(f"/c/{ci.json().get('certificate_id')}")
check("deleted cert verifies as 404", vdel.status_code == 404, vdel.status_code)

# Deleting an unknown intern 404s.
d404 = client.delete("/admin/interns/usr_does_not_exist", headers=ADMIN)
check("delete unknown intern 404", d404.status_code == 404, d404.status_code)

print(f"\n==== RESULT: {passed} passed, {failed} failed ====")
sys.exit(1 if failed else 0)
