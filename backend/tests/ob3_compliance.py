"""Open Badges 3.0 / W3C VC 2.0 compliance + independent interop tests.

These tests PROVE external verifiability: the signature is checked by a
verifier that does NOT use the application's own signer object. We re-derive
the Ed25519 public key from the did:key in the credential and verify the
eddsa-jcs-2022 proof with a from-scratch canonicalization + Ed25519 check.

Run:  python tests/ob3_compliance.py
"""
import base64
import json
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

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from fastapi.testclient import TestClient

from app.main import app
from app.db import init_db

ADMIN = {"Authorization": "Bearer dev-admin-token-change-me"}

# Fresh DB
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "oxiverse_certs.db")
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


# --- did:key decode (independent of app.signer) ---------------------------
_ED25519_MULTICODEC = b"\xed\x01"
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _b58decode(s: str) -> bytes:
    n = 0
    for ch in s:
        n = n * 58 + _B58.index(ch)
    out = n.to_bytes((n.bit_length() + 7) // 8, "big")
    pad = 0
    for ch in s:
        if ch == _B58[0]:
            pad += 1
        else:
            break
    return b"\x00" * pad + out


def did_key_to_pubkey(did: str) -> bytes:
    # did:key:z<base58(multicodec + raw pubkey)>
    fragment = did.split(":", 2)[-1]
    assert fragment.startswith("z")
    raw = _b58decode(fragment[1:])
    assert raw[:2] == _ED25519_MULTICODEC, "expected Ed25519 multicodec"
    return raw[2:]


# --- RFC8785 JCS canonicalizer (independent reimplementation) --------------
def _esc(s: str) -> str:
    out = []
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif o < 0x20:
            out.append("\\u%04x" % o)
        else:
            out.append(ch)
    return "".join(out)


def _val(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, str):
        return '"' + _esc(v) + '"'
    if isinstance(v, dict):
        keys = sorted(v.keys(), key=lambda k: [ord(c) for c in k])
        return "{" + ",".join('"%s":%s' % (_esc(k), _val(v[k])) for k in keys) + "}"
    if isinstance(v, list):
        return "[" + ",".join(_val(x) for x in v) + "]"
    raise TypeError(str(type(v)))


def jcs_claim_set(obj) -> bytes:
    claim_set = {k: obj[k] for k in obj if k != "proof"}
    return _val(claim_set).encode("utf-8")


def independent_verify(vc: dict) -> bool:
    """Verify eddsa-jcs-2022 proof WITHOUT using app signer."""
    proof = vc.get("proof", {})
    if proof.get("type") != "DataIntegrityProof" or proof.get("cryptosuite") != "eddsa-jcs-2022":
        return False
    if proof.get("proofPurpose") != "assertionMethod":
        return False
    did = vc["issuer"]["id"] if isinstance(vc.get("issuer"), dict) else vc["issuer"]
    pub = Ed25519PublicKey.from_public_bytes(did_key_to_pubkey(did))
    canonical = jcs_claim_set(vc)
    sig = base64.urlsafe_b64decode(proof["proofValue"] + "=" * (-len(proof["proofValue"]) % 4))
    try:
        pub.verify(sig, canonical)
        return True
    except Exception:
        return False


print("== OB3 / VC2.0 compliance: issue + fetch credential ==")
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
check("issue 200", resp.status_code == 200, resp.text)
cid = resp.json()["certificate_id"]

cred_resp = client.get(f"/admin/certificates/{cid}/credential.json", headers=ADMIN)
vc = cred_resp.json()

print("== structural conformance ==")
check("both @context URLs present",
      "https://www.w3.org/2018/credentials/v1" in vc["@context"]
      and "https://purl.imsglobal.org/spec/ob/v3p0/context.json" in vc["@context"], vc.get("@context"))
check("type includes VerifiableCredential", "VerifiableCredential" in vc["type"], vc.get("type"))
check("type includes OpenBadgeCredential", "OpenBadgeCredential" in vc["type"], vc.get("type"))
ach = vc["credentialSubject"]["achievement"]
check("achievement is typed Achievement", ach.get("type") == "Achievement", ach)
check("achievement has id", bool(ach.get("id")), ach)
check("achievement has criteria.narrative", bool(ach.get("criteria", {}).get("narrative")), ach)
check("proof is DataIntegrityProof", vc["proof"]["type"] == "DataIntegrityProof", vc["proof"])
check("proof cryptosuite eddsa-jcs-2022", vc["proof"]["cryptosuite"] == "eddsa-jcs-2022", vc["proof"])
check("proof purpose assertionMethod", vc["proof"]["proofPurpose"] == "assertionMethod", vc["proof"])
check("verificationMethod is did:key", vc["proof"]["verificationMethod"].startswith("did:key:z"), vc["proof"])
check("recipient id carried (not email)", "usr_7H2K9Q" in vc["credentialSubject"]["id"], vc["credentialSubject"])

print("== INDEPENDENT verification (no app signer) ==")
check("independent verifier accepts signature", independent_verify(vc) is True, "external verify failed")

print("== TAMPER detection (external verifier must reject) ==")
tampered = json.loads(json.dumps(vc))
tampered["credentialSubject"]["name"] = "Attacker Name"
check("tampered credential REJECTED by independent verifier",
      independent_verify(tampered) is False, "tamper should fail")
tampered2 = json.loads(json.dumps(vc))
tampered2["proof"]["proofValue"] = "AAAA"  # garbage signature
check("garbage proof REJECTED by independent verifier",
      independent_verify(tampered2) is False, "garbage proof should fail")

print("== public /c/{id} exposes compliance fields ==")
v = client.get(f"/c/{cid}").json()
check("verify returns cryptosuite", v.get("cryptosuite") == "eddsa-jcs-2022", v)
check("verify returns issuer did:key", (v.get("issuer_did_key") or "").startswith("did:key:z"), v)
check("verify returns contexts", isinstance(v.get("contexts"), list) and len(v["contexts"]) == 2, v)

print(f"\n==== OB3 RESULT: {passed} passed, {failed} failed ====")
sys.exit(1 if failed else 0)
