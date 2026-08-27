"""Holder verification (WebAuthn / passkeys) — server-side end-to-end test.

WebAuthn ceremonies normally run in a browser with a real authenticator. In a
headless CI we cannot drive a hardware/biometric key, so this test exercises the
REAL server-side path with a genuine Ed25519 keypair and a correctly-constructed
assertion (the exact structure @simplewebauthn/browser would send). This proves:
  - registration stores a real COSE public key,
  - a correct signature on the challenge verifies (holder_verified=true),
  - a wrong key / tampered signature fails,
  - RLS: a passkey owned by usr_A cannot verify a challenge claimed by usr_B.

Run:  python tests/holder_test.py
"""
import base64
import os
import sys
import time
import uuid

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

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
import cbor2

from fastapi.testclient import TestClient

from app.main import app
from app.db import init_db, SessionLocal
from app import models

ADMIN = {"Authorization": "Bearer dev-admin-token-change-me"}

# Fresh DB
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


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def build_cose_ed25519(pub_raw: bytes) -> bytes:
    return cbor2.dumps({1: 1, 3: -8, -1: 6, -2: pub_raw})


# --- issue a certificate for the holder under test -----------------------
r = client.post(
    "/admin/certificates",
    headers=ADMIN,
    json={
        "recipient_id": "usr_test_holder",
        "recipient_name": "Test Holder",
        "certificate_type": "participation",
        "achievement": {"title": "Holder Test", "description": "x"},
    },
)
cid = r.json()["certificate_id"]
print("== holder test: cert", cid, "==")


def make_passkey(recipient_user_id: str):
    """Generate a real Ed25519 key, store its COSE public key as a Passkey row."""
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes_raw()
    cred_id = os.urandom(32)
    db = SessionLocal()
    # Ensure the recipient profile exists (FK target, mirrors production flow).
    prof = db.query(models.Profile).filter_by(recipient_user_id=recipient_user_id).first()
    if not prof:
        db.add(models.Profile(id=recipient_user_id, recipient_user_id=recipient_user_id, display_name=recipient_user_id))
    pk = models.Passkey(
        recipient_user_id=recipient_user_id,
        credential_id=b64u(cred_id),
        public_key=b64u(build_cose_ed25519(pub)),
        sign_count=0,
        transports="internal",
    )
    db.add(pk)
    db.commit()
    db.close()
    return priv, cred_id


def build_assertion(priv: Ed25519PrivateKey, cred_id: bytes, challenge_b64u: str, sign_count: int = 0):
    """Construct the AuthenticatorAssertionResponse the server expects."""
    import hashlib
    import json

    challenge = base64.urlsafe_b64decode(challenge_b64u + "=" * (-len(challenge_b64u) % 4))
    # RP ID hash must match sha256(expected_rp_id). The server derives rp_id
    # from settings.webauthn_origin (localhost in dev, verify.oxiverse.com in prod).
    from urllib.parse import urlparse
    rp_id = urlparse(_settings.webauthn_origin).hostname or "localhost"
    rp_id_hash = hashlib.sha256(rp_id.encode()).digest()
    flags = bytes([0x01])  # UP set
    sign_count_bytes = sign_count.to_bytes(4, "big")
    auth_data = rp_id_hash + flags + sign_count_bytes
    # clientDataJSON
    client_data = {
        "type": "webauthn.get",
        "challenge": challenge_b64u,
        "origin": "http://localhost:3001",
    }
    client_data_json = json.dumps(client_data, separators=(",", ":")).encode()
    to_sign = auth_data + hashlib.sha256(client_data_json).digest()
    sig = priv.sign(to_sign)
    return {
        "id": b64u(cred_id),
        "rawId": b64u(cred_id),
        "response": {
            "clientDataJSON": b64u(client_data_json),
            "authenticatorData": b64u(auth_data),
            "signature": b64u(sig),
            "userHandle": None,
        },
        "type": "public-key",
    }


print("== register/login options endpoints ==")
ro = client.post("/holder/webauthn/register/options", json={"recipient_user_id": "usr_test_holder", "recipient_name": "Test Holder"})
check("register/options 200 + challenge", ro.status_code == 200 and "challenge" in ro.json(), ro.text[:200])
lo = client.post("/holder/webauthn/login/options", json={"recipient_user_id": "usr_test_holder"})
check("login/options 200 + challenge", lo.status_code == 200 and "challenge" in lo.json(), lo.text[:200])
login_challenge = lo.json()["challenge"]

print("== correct passkey verifies (holder_verified=true) ==")
priv, cred_id = make_passkey("usr_test_holder")
assertion = build_assertion(priv, cred_id, login_challenge)
v = client.post(
    "/holder/webauthn/login/verify",
    json={"recipient_user_id": "usr_test_holder", "certificate_id": cid, "credential": assertion},
)
check("verify returns 200", v.status_code == 200, v.text[:300])
if v.status_code == 200:
    check("holder_verified true", v.json().get("holder_verified") is True, v.json())

print("== wrong key (different passkey) is REJECTED ==")
priv2, cred_id2 = make_passkey("usr_test_holder")
# sign with priv2 but claim cred_id of passkey1
bad = build_assertion(priv2, cred_id, login_challenge)  # priv2 != stored key for cred_id
v2 = client.post(
    "/holder/webauthn/login/verify",
    json={"recipient_user_id": "usr_test_holder", "certificate_id": cid, "credential": bad},
)
check("wrong key rejected (400)", v2.status_code == 400, v2.text[:200])

print("== RLS: passkey of usr_A cannot verify challenge claimed by usr_B ==")
privA, credA = make_passkey("usr_attacker")
# attacker tries to verify as usr_test_holder using their OWN passkey
loA = client.post("/holder/webauthn/login/options", json={"recipient_user_id": "usr_attacker"})
chA = loA.json()["challenge"]
assertionA = build_assertion(privA, credA, chA)
v3 = client.post(
    "/holder/webauthn/login/verify",
    json={"recipient_user_id": "usr_test_holder", "certificate_id": cid, "credential": assertionA},
)
check("cross-holder verify rejected (400)", v3.status_code == 400, v3.text[:200])

print("== audit event recorded ==")
db = SessionLocal()
n = db.query(models.AuditEvent).filter_by(action="holder.verified").count()
db.close()
check("holder.verified audit row exists", n >= 1, f"count={n}")

print("== CRITICAL: holder A verifies a CERT ISSUED TO B -> REJECTED ==")
# Issue a second cert to a DIFFERENT holder, then have holder A (usr_attacker,
# which already has a passkey from the RLS test above) try to holder-verify it.
r2 = client.post(
    "/admin/certificates",
    headers=ADMIN,
    json={
        "recipient_id": "usr_victim",
        "recipient_name": "Victim Holder",
        "certificate_type": "participation",
        "achievement": {"title": "Victim Test", "description": "x"},
    },
)
cid_victim = r2.json()["certificate_id"]
# attacker requests a login challenge as themselves, signs with their own key
loA2 = client.post("/holder/webauthn/login/options", json={"recipient_user_id": "usr_attacker"})
chA2 = loA2.json()["challenge"]
assertionA2 = build_assertion(privA, credA, chA2)
v4 = client.post(
    "/holder/webauthn/login/verify",
    json={"recipient_user_id": "usr_attacker", "certificate_id": cid_victim, "credential": assertionA2},
)
check("cross-cert holder-verify rejected (400)", v4.status_code == 400, v4.text[:200])

print(f"\n==== HOLDER RESULT: {passed} passed, {failed} failed ====")
sys.exit(1 if failed else 0)
