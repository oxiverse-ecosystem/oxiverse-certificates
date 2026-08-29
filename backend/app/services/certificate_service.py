"""Certificate issuance + verification service.

This is the "brain" of the system. All trust decisions live here, including
Row-Level Security (RLS):
  - Public verification (anyone)            -> verify_public()
  - Holder-scoped reads (recipient only)    -> must pass recipient_user_id
  - Issuer/admin operations (privileged)    -> admin-only endpoints

The signed credential JSON is the SOURCE OF TRUTH. The SVG/PDF are just the
visual layer derived from it.

Cryptographic root of trust: the issuer private key never leaves the signer.
"""
from __future__ import annotations

import base64
import datetime

from sqlalchemy.orm import Session

from app import models
from app.config import settings
from app.crypto.ids import generate_certificate_id, generate_credential_id
from app.crypto.signer import get_signer, jcs_canonicalize
from app.credentials.builder import build_credential
from app.rendering.qr import qr_png_data_uri, qr_png_bytes
from app.rendering.svg import render_svg
from app.schemas import IssueRequest, VerificationResult


def _iso_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _date_today() -> str:
    """Issue date as a calendar date (YYYY-MM-DD). Certificates do not expire,
    so we store a clean date rather than a full timestamp."""
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def _pretty_date(iso: str) -> str:
    try:
        dt = datetime.datetime.fromisoformat(iso)
    except Exception:
        return iso
    return dt.strftime("%d %B %Y")


def _ensure_profile(db: Session, recipient_user_id: str, display_name: str) -> None:
    """Upsert a recipient profile (FK target for certificates + RLS anchor).

    In the PoC admin flow there is no Supabase Auth session, so the profile id is
    the recipient_user_id string itself (a placeholder for the future auth.users
    uuid). When Supabase Auth is wired, signup will insert the real uuid and this
    becomes a no-op for existing recipients.
    """
    existing = db.query(models.Profile).filter_by(recipient_user_id=recipient_user_id).first()
    if existing:
        if display_name and existing.display_name != display_name:
            existing.display_name = display_name
        return
    db.add(
        models.Profile(
            id=recipient_user_id,  # PoC placeholder; replaced by auth.users uuid at signup
            recipient_user_id=recipient_user_id,
            display_name=display_name,
        )
    )
    db.flush()


def issue_certificate(db: Session, req: IssueRequest) -> dict:
    """Admin-only. Creates id, credential, signature, SVG, PDF, QR. Returns summary."""
    signer = get_signer()
    year = datetime.datetime.now(datetime.timezone.utc).year
    certificate_id = generate_certificate_id(db, req.certificate_type, year)
    credential_id = generate_credential_id()

    # Ensure the recipient has a profile row (FK target + RLS anchor).
    # PoC: profile id = recipient_user_id (placeholder until Supabase Auth mints
    # the real auth.users uuid at signup). When auth is wired, signup creates the
    # profile with the real uuid; this upsert becomes a no-op for existing users.
    _ensure_profile(db, req.recipient_id, req.recipient_name)

    issued_at = req.valid_from or _date_today()

    # 1. Build the (unsigned) VC.
    unsigned = build_credential(
        certificate_id=certificate_id,
        credential_id=credential_id,
        recipient_user_id=req.recipient_id,
        recipient_name=req.recipient_name,
        certificate_type=req.certificate_type,
        achievement_type=req.achievement.type,
        achievement_title=req.achievement.title,
        achievement_description=req.achievement.description,
        issued_at=issued_at,
        expires_at=req.expires_at,
        template_version=req.template_version,
        credential_version=req.credential_version,
        internship=req.internship.model_dump() if req.internship else None,
    )

    # 2. Canonicalize (JCS) and sign with the eddsa-jcs-2022 Data Integrity proof.
    canonical = jcs_canonicalize(unsigned).encode("utf-8")
    signature = signer.sign(canonical)
    proof = {
        "type": "DataIntegrityProof",
        "cryptosuite": "eddsa-jcs-2022",
        "created": _iso_now(),
        "proofPurpose": "assertionMethod",
        "verificationMethod": signer.verification_method_id(),
        # base64url (urlsafe, no padding) per eddsa-jcs-2022.
        "proofValue": base64.urlsafe_b64encode(signature).rstrip(b"=").decode(),
    }
    signed_vc = dict(unsigned)
    signed_vc["proof"] = proof
    credential_json = jcs_canonicalize(signed_vc)  # store canonical form

    # 3. Persist certificate + credential records.
    cert = models.Certificate(
        certificate_id=certificate_id,
        credential_id=credential_id,
        recipient_user_id=req.recipient_id,
        recipient_name=req.recipient_name,
        certificate_type=req.certificate_type,
        issued_at=issued_at,
        valid_from=issued_at,
        expires_at=req.expires_at,
        status="ACTIVE",
        template_version=req.template_version,
        credential_version=req.credential_version,
    )
    db.add(cert)
    db.flush()
    cred = models.Credential(
        certificate_id=certificate_id,
        credential_json=credential_json,
        signature=base64.b64encode(signature).decode(),
    )
    db.add(cred)

    # 4. Audit.
    _audit(db, "certificate.issued", certificate_id, req.admin_actor,
           {"recipient": req.recipient_id, "type": req.certificate_type})

    db.commit()

    # 5. Render visual artifacts (SVG canonical + PDF distribution) using the
    #    Oxiverse Inkscape template with a true-B&W logo QR stamped at rect49.
    verify_url = f"{settings.verify_base_url}/c/{certificate_id}"
    from app.rendering.qr import qr_png_bytes

    qr = qr_png_bytes(verify_url, logo_variant="bw", chip_bg="white")
    internship = req.internship.model_dump() if req.internship else {}
    svg_data = {
        "recipient_name": req.recipient_name,
        "achievement_title": req.achievement.title,
        "achievement_description": req.achievement.description,
        "certificate_id": certificate_id,
        "issued_date": _pretty_date(issued_at),
        "issuer_name": settings.issuer_name,
        "issuer_legal_name": settings.issuer_legal_name,
        "verify_url": verify_url,
        "status_label": "VALID",
        "qr_png": qr,
        "credential_id": credential_id,
        "date_of_joining": internship.get("date_of_joining", ""),
        "date_of_ending": internship.get("date_of_ending", ""),
        "duration": internship.get("duration", ""),
        "mission_given": internship.get("mission_given", ""),
        "key_contributions": internship.get("key_contributions", ""),
        "program": internship.get("program", ""),
    }
    try:
        from app.rendering.pdf import svg_to_pdf
        from app.rendering.svg import render_svg

        svg = render_svg(svg_data)
        pdf = svg_to_pdf(svg)
    except Exception as e:  # rendering must never break issuance
        svg, pdf = "", b""
        _audit(db, "certificate.render_failed", certificate_id, "system", {"error": str(e)})
        db.commit()

    return {
        "certificate_id": certificate_id,
        "credential_id": credential_id,
        "recipient_name": req.recipient_name,
        "status": "ACTIVE",
        "verify_url": verify_url,
        "svg": svg,
        "pdf_bytes": pdf,
        "credential": signed_vc,
    }


def render_artifacts(certificate_id: str, db: Session) -> tuple[str, bytes]:
    """Render SVG+PDF for a cert on demand from the stored Certificate row + signed VC.

    Artifacts are never persisted to disk — the DB is the source of truth and the
    visual layer is fully derivable. Never re-signs — the VC is reused as-is.
    Returns (svg_text, pdf_bytes); either may be empty on render failure.
    """
    import json

    from fastapi import HTTPException

    cert = db.query(models.Certificate).filter_by(certificate_id=certificate_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found")
    cred = db.query(models.Credential).filter_by(certificate_id=certificate_id).first()
    vc = json.loads(cred.credential_json) if cred and cred.credential_json else {}
    oxi = vc.get("oxiverse", {}) or {}
    internship = oxi.get("internship", {}) or {}

    from app.rendering.qr import qr_png_bytes

    verify_url = f"{settings.verify_base_url}/c/{certificate_id}"
    qr = qr_png_bytes(verify_url, logo_variant="bw", chip_bg="white")

    issued = cert.issued_at
    if isinstance(issued, datetime.datetime):
        issued_date = issued.strftime("%d %B %Y")
    else:
        # stored as an ISO string (possibly with microseconds / tz) -> pretty it
        issued_date = _pretty_date(str(issued or ""))

    svg_data = {
        "recipient_name": cert.recipient_name,
        "achievement_title": vc.get("name", ""),
        "achievement_description": vc.get("description", ""),
        "certificate_id": cert.certificate_id,  # serial shown in the CREDENTIAL_ID slot
        "issued_date": issued_date,
        "issuer_name": settings.issuer_name,
        "issuer_legal_name": settings.issuer_legal_name,
        "verify_url": verify_url,
        "status_label": cert.status,
        "qr_png": qr,
        "credential_id": cert.credential_id,
        "date_of_joining": internship.get("date_of_joining", ""),
        "date_of_ending": internship.get("date_of_ending", ""),
        "duration": internship.get("duration", ""),
        "mission_given": internship.get("mission_given", ""),
        "key_contributions": internship.get("key_contributions", ""),
        "program": internship.get("program", ""),
    }
    from app.rendering.svg import render_svg
    from app.rendering.pdf import svg_to_pdf

    svg = render_svg(svg_data)
    pdf = svg_to_pdf(svg)
    return svg, pdf


def verify_signature(credential_json: str) -> tuple[bool, str]:
    """Re-derive the canonical claim set, drop the proof, re-sign, compare."""
    import json

    signer = get_signer()
    vc = json.loads(credential_json)
    proof = vc.get("proof")
    if not proof:
        return False, "missing proof"
    claim_set = {k: v for k, v in vc.items() if k != "proof"}
    canonical = jcs_canonicalize(claim_set).encode("utf-8")
    try:
        # proofValue is base64url (urlsafe, unpadded) per eddsa-jcs-2022.
        sig = base64.urlsafe_b64decode(proof["proofValue"] + "=" * (-len(proof["proofValue"]) % 4))
    except Exception:
        return False, "bad proofValue"
    ok = signer.verify(canonical, sig)
    return ok, "ok" if ok else "signature mismatch"


def verify_public(db: Session, certificate_id: str) -> VerificationResult | None:
    """Anyone can verify a certificate (public endpoint)."""
    cert = (
        db.query(models.Certificate)
        .filter(models.Certificate.certificate_id == certificate_id)
        .first()
    )
    if not cert:
        return None
    cred_row = (
        db.query(models.Credential)
        .filter(models.Credential.certificate_id == certificate_id)
        .first()
    )
    sig_valid, _ = verify_signature(cred_row.credential_json) if cred_row else (False, "no credential")

    # Compliance transparency fields pulled from the stored VC.
    cryptosuite = None
    issuer_did_key = None
    contexts = None
    if cred_row:
        try:
            import json as _json

            _vc = _json.loads(cred_row.credential_json)
            cryptosuite = (_vc.get("oxiverse") or {}).get("cryptosuite")
            issuer_did_key = (_vc.get("issuer") or {}).get("id") if isinstance(_vc.get("issuer"), dict) else _vc.get("issuer")
            contexts = _vc.get("@context")
        except Exception:
            pass

    rev = (
        db.query(models.Revocation)
        .filter(models.Revocation.certificate_id == certificate_id)
        .first()
    )
    return VerificationResult(
        certificate_id=cert.certificate_id,
        credential_id=cert.credential_id,
        status=cert.status,
        signature_valid=sig_valid,
        recipient_name=cert.recipient_name,
        achievement_title=cert.__dict__.get("achievement_title", "") or _subject_title(cred_row),
        issuer_name=settings.issuer_name,
        issued_at=cert.issued_at,
        expires_at=cert.expires_at,
        revoked_at=rev.revoked_at if rev else None,
        revocation_reason=rev.reason if rev else None,
        cryptosuite=cryptosuite,
        issuer_did_key=issuer_did_key,
        contexts=contexts,
    )


def _subject_title(cred_row) -> str:
    import json

    if not cred_row:
        return ""
    try:
        vc = json.loads(cred_row.credential_json)
        ach = vc.get("credentialSubject", {}).get("achievement", {})
        return ach.get("name") or ach.get("title") or ""
    except Exception:
        return ""


def revoke_certificate(db: Session, certificate_id: str, reason: str, actor: str) -> bool:
    cert = (
        db.query(models.Certificate)
        .filter(models.Certificate.certificate_id == certificate_id)
        .first()
    )
    if not cert:
        return False
    cert.status = "REVOKED"
    rev = models.Revocation(
        certificate_id=certificate_id,
        reason=reason,
        revoked_at=_iso_now(),
        revoked_by=actor,
    )
    db.add(rev)
    _audit(db, "certificate.revoked", certificate_id, actor, {"reason": reason})
    db.commit()
    return True


def suspend_certificate(db: Session, certificate_id: str, reason: str, actor: str) -> bool:
    cert = (
        db.query(models.Certificate)
        .filter(models.Certificate.certificate_id == certificate_id)
        .first()
    )
    if not cert:
        return False
    cert.status = "SUSPENDED"
    _audit(db, "certificate.suspended", certificate_id, actor, {"reason": reason})
    db.commit()
    return True


def restore_certificate(db: Session, certificate_id: str, actor: str) -> bool:
    cert = (
        db.query(models.Certificate)
        .filter(models.Certificate.certificate_id == certificate_id)
        .first()
    )
    if not cert:
        return False
    cert.status = "ACTIVE"
    _audit(db, "certificate.restored", certificate_id, actor, {})
    db.commit()
    return True


def delete_intern(db: Session, recipient_user_id: str, actor: str = "admin") -> dict:
    """Prod-like intern removal.

    Deletes the intern's ``Profile`` AND every artifact tied to that recipient:
      - Certificate rows
      - Credential rows (the signed Verifiable Credentials — the source of truth)
      - Revocation rows
      - VerificationSession rows (holder-verify challenges)
      - Passkey rows (the recipient's WebAuthn credentials)
      - AuditEvent rows that reference the deleted certificates

    SQLite has no FK cascade by default, so children are deleted explicitly
    before the parent profile. Returns a summary; ``found=False`` if the
    recipient profile does not exist (caller should 404).
    """
    profile = (
        db.query(models.Profile)
        .filter(models.Profile.recipient_user_id == recipient_user_id)
        .first()
    )
    if not profile:
        return {"found": False}

    certs = (
        db.query(models.Certificate)
        .filter(models.Certificate.recipient_user_id == recipient_user_id)
        .all()
    )
    cert_ids = [c.certificate_id for c in certs]
    n_certs = len(certs)

    # Child rows first (SQLite has no FK cascade by default).
    if cert_ids:
        db.query(models.VerificationSession).filter(
            models.VerificationSession.certificate_id.in_(cert_ids)
        ).delete(synchronize_session=False)
        db.query(models.Revocation).filter(
            models.Revocation.certificate_id.in_(cert_ids)
        ).delete(synchronize_session=False)
        db.query(models.Credential).filter(
            models.Credential.certificate_id.in_(cert_ids)
        ).delete(synchronize_session=False)
        db.query(models.AuditEvent).filter(
            models.AuditEvent.certificate_id.in_(cert_ids)
        ).delete(synchronize_session=False)

    db.query(models.Certificate).filter(
        models.Certificate.recipient_user_id == recipient_user_id
    ).delete(synchronize_session=False)

    # Passkeys + the profile (the recipient identity itself).
    db.query(models.Passkey).filter(
        models.Passkey.recipient_user_id == recipient_user_id
    ).delete(synchronize_session=False)
    db.delete(profile)

    _audit(db, "intern.deleted", None, actor, {
        "recipient_user_id": recipient_user_id,
        "certificates_deleted": n_certs,
    })
    db.commit()
    return {"found": True, "certificates_deleted": n_certs}


# --- RLS-scoped holder access -------------------------------------------
def list_for_holder(db: Session, recipient_user_id: str) -> list[models.Certificate]:
    """RLS: a holder sees ONLY their own certificates."""
    return (
        db.query(models.Certificate)
        .filter(models.Certificate.recipient_user_id == recipient_user_id)
        .all()
    )


def get_for_holder(db: Session, recipient_user_id: str, certificate_id: str):
    """RLS: holder-scoped single read."""
    return (
        db.query(models.Certificate)
        .filter(
            models.Certificate.recipient_user_id == recipient_user_id,
            models.Certificate.certificate_id == certificate_id,
        )
        .first()
    )


def _audit(db: Session, action: str, certificate_id: str | None, actor: str, detail: dict) -> None:
    import json

    db.add(
        models.AuditEvent(
            action=action,
            certificate_id=certificate_id,
            actor=actor,
            detail=json.dumps(detail),
        )
    )


def log_audit(db: Session, action: str, certificate_id: str | None, actor: str, detail: dict | None = None) -> None:
    """Public audit hook (used by download endpoints and external callers)."""
    _audit(db, action, certificate_id, actor, detail or {})
    db.commit()
