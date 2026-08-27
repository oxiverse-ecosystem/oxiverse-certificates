"""WebAuthn / passkey holder-verification service (Phase 6).

This is the "holder verification" half of the two-state verification model:
- CERTIFICATE verification  -> "is this credential authentic + not revoked?"
- HOLDER verification       -> "has the presenter proven control of it?"

We use the `webauthn` library (W3C WebAuthn Level 3, ed25519/cose). The RP
config (rp_id / origin) is derived from config so localhost dev and the
verify.oxiverse.com origin both work. Passkey private keys NEVER reach the
server — only the COSE public key + sign count are stored (Passkey model).

Privacy: a holder can only prove control of credentials whose recipient_user_id
matches the passkey's recipient_user_id (RLS-style check at verify time).
"""
from __future__ import annotations

import base64
import datetime
import json
import os
import uuid

from sqlalchemy.orm import Session
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers.structs import (
    AttestationConveyancePreference,
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    UserVerificationRequirement,
)

from app import models
from app.config import settings

# RP configuration. For dev we use localhost; in prod the origin is
# https://verify.oxiverse.com and rp_id "verify.oxiverse.com".
RP_NAME = "Oxiverse Certificates"


def _rp_id() -> str:
    # Derive from the configured WebAuthn origin host. For dev this is
    # localhost (so the browser ceremony on http://localhost:3001 works);
    # in prod it is verify.oxiverse.com.
    from urllib.parse import urlparse

    host = urlparse(settings.webauthn_origin).hostname or "localhost"
    return host


def _origin() -> str:
    # Browser origin that performs the WebAuthn ceremony. Must match the page
    # the user is on (dev: Next.js dev server; prod: verify site).
    return settings.webauthn_origin


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _challenge_key(credential_id: str) -> str:
    # store challenge server-side keyed by recipient+cred for 2-min TTL
    return f"holder_challenge:{credential_id}"


# --- Registration --------------------------------------------------------
def registration_options(recipient_user_id: str, recipient_name: str) -> dict:
    """Issue a challenge for the holder to create a passkey."""
    user_handle = recipient_user_id.encode("utf-8")
    opts = generate_registration_options(
        rp_id=_rp_id(),
        rp_name=RP_NAME,
        user_id=user_handle,
        user_name=recipient_user_id,
        user_display_name=recipient_name,
        challenge=os.urandom(32),
        timeout=60000,
        attestation=AttestationConveyancePreference.NONE,
        authenticator_selection=AuthenticatorSelectionCriteria(
            user_verification=UserVerificationRequirement.PREFERRED,
        ),
    )
    # Persist challenge (in-memory dict for PoC; prod = Redis/KMS). Keyed by
    # recipient id since the browser hasn't returned a credential id yet.
    _CHALLENGES[recipient_user_id] = (
        base64.urlsafe_b64encode(opts.challenge).rstrip(b"=").decode(),
        (_now_iso()),
    )
    return json.loads(options_to_json(opts))


def register_credential(db: Session, recipient_user_id: str, credential: dict) -> dict:
    """Verify the attestation; store the passkey public key."""
    chal = _CHALLENGES.get(recipient_user_id)
    if not chal:
        raise ValueError("no pending registration challenge")
    expected_challenge = chal[0]
    expected_challenge_bytes = base64.urlsafe_b64decode(expected_challenge + "=" * (-len(expected_challenge) % 4))
    res = verify_registration_response(
        credential=credential,
        expected_challenge=expected_challenge_bytes,
        expected_rp_id=_rp_id(),
        expected_origin=_origin(),
        require_user_presence=False,
    )
    # Store. credential_id + public key (COSE) from the verified result.
    cred_id = base64.urlsafe_b64encode(res.credential_id).rstrip(b"=").decode()
    pk_b64 = base64.urlsafe_b64encode(res.credential_public_key).rstrip(b"=").decode()
    # Remove any prior passkey with same credential_id (re-register safe).
    db.query(models.Passkey).filter_by(credential_id=cred_id).delete()
    pk = models.Passkey(
        recipient_user_id=recipient_user_id,
        credential_id=cred_id,
        public_key=pk_b64,
        sign_count=int(res.sign_count),
        transports=",".join(credential.get("transports") or []),
    )
    db.add(pk)
    db.flush()
    _audit(db, "holder.passkey.registered", None, recipient_user_id, {"credential_id": cred_id})
    db.commit()
    _CHALLENGES.pop(recipient_user_id, None)
    return {"ok": True, "credential_id": cred_id}


# --- Authentication (holder verification) ---------------------------------
def authentication_options(recipient_user_id: str, db: Session) -> dict:
    """Issue a 32-byte challenge the holder signs with their passkey."""
    pks = db.query(models.Passkey).filter_by(recipient_user_id=recipient_user_id).all()
    allow = [
        PublicKeyCredentialDescriptor(
            id=base64.urlsafe_b64decode(p.credential_id + "=" * (-len(p.credential_id) % 4))
        )
        for p in pks
    ]
    opts = generate_authentication_options(
        rp_id=_rp_id(),
        challenge=os.urandom(32),
        timeout=120000,
        allow_credentials=allow,
        user_verification=UserVerificationRequirement.PREFERRED,
    )
    # Persist challenge (single holder may have multiple passkeys; key by recipient)
    _CHALLENGES[recipient_user_id] = (
        base64.urlsafe_b64encode(opts.challenge).rstrip(b"=").decode(),
        _now_iso(),
    )
    return json.loads(options_to_json(opts))


def verify_holder(
    db: Session,
    recipient_user_id: str,
    certificate_id: str,
    credential: dict,
) -> dict:
    """Verify the passkey assertion; if valid, mark holder-verified for the cert.

    RLS: the holder can only prove control of certificates whose
    recipient_user_id matches their own passkey recipient_user_id.
    """
    chal = _CHALLENGES.get(recipient_user_id)
    if not chal:
        raise ValueError("no pending authentication challenge")
    expected_challenge = chal[0]
    expected_challenge_bytes = base64.urlsafe_b64decode(expected_challenge + "=" * (-len(expected_challenge) % 4))

    # Normalize credential id to our stored form.
    raw_id = credential.get("rawId")
    if raw_id:
        cid_bytes = base64.urlsafe_b64decode(raw_id + "=" * (-len(raw_id) % 4))
    elif credential.get("id"):
        cid_bytes = base64.urlsafe_b64decode(credential["id"] + "=" * (-len(credential["id"]) % 4))
    else:
        raise ValueError("missing credential id")
    cid_b64 = base64.urlsafe_b64encode(cid_bytes).rstrip(b"=").decode()

    pk = db.query(models.Passkey).filter_by(credential_id=cid_b64).first()
    if not pk:
        raise ValueError("unknown passkey")
    # RLS: passkey must belong to the claiming holder.
    if pk.recipient_user_id != recipient_user_id:
        raise ValueError("passkey does not belong to this holder")

    # CRITICAL: the passkey only proves control of credentials issued to its
    # OWNER. Without binding the passkey holder to the certificate's recipient,
    # any verified holder could "holder-verify" a certificate issued to someone
    # else. Reject if the cert was not issued to this passkey's holder.
    cert = db.query(models.Certificate).filter_by(certificate_id=certificate_id).first()
    if not cert:
        raise ValueError("unknown certificate")
    if cert.recipient_user_id != pk.recipient_user_id:
        raise ValueError("passkey holder is not the recipient of this certificate")

    try:
        res = verify_authentication_response(
            credential=credential,
            expected_challenge=expected_challenge_bytes,
            expected_rp_id=_rp_id(),
            expected_origin=_origin(),
            credential_public_key=base64.urlsafe_b64decode(pk.public_key + "=" * (-len(pk.public_key) % 4)),
            credential_current_sign_count=int(pk.sign_count),
            require_user_verification=False,
        )
    except Exception as e:  # InvalidSignature / mismatch -> reject as bad assertion
        raise ValueError(f"passkey assertion failed: {e}")
    # Update sign count.
    pk.sign_count = int(res.new_sign_count)
    # Mark verification session.
    vs = models.VerificationSession(
        certificate_id=certificate_id,
        challenge=expected_challenge,
        expires_at=(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=2)).isoformat(),
        verified_at=_now_iso(),
        holder_user_id=recipient_user_id,
    )
    db.add(vs)
    _audit(db, "holder.verified", certificate_id, recipient_user_id, {"credential_id": cid_b64})
    db.commit()
    return {
        "ok": True,
        "holder_verified": True,
        "recipient_user_id": recipient_user_id,
        "certificate_id": certificate_id,
        "verified_at": vs.verified_at,
    }


# --- in-memory challenge store (PoC; swap for Redis/KMS) ------------------
_CHALLENGES: dict[str, tuple[str, str]] = {}


def _audit(db, action, certificate_id, actor, detail):
    import json

    db.add(
        models.AuditEvent(
            action=action,
            certificate_id=certificate_id,
            actor=actor,
            detail=json.dumps(detail),
        )
    )
