"""Oxiverse Certificates API.

FastAPI = the trust / business-logic layer (the "brain"). Supabase later becomes
infrastructure (Postgres + Auth + Storage); Next.js becomes the "face".

Phases covered by this implementation:
  Phase 1  Certificate engine (DB, ID, SVG, QR, PDF)
  Phase 2  Public verification (QR -> status)
  Phase 3  VC 2.0 + Ed25519/EdDSA cryptographic signing
  Phase 4  Credential ownership (recipient scoping / RLS)
  Phase 8  Admin dashboard primitives (issue / revoke / suspend / restore / list)
"""
from __future__ import annotations

import io
import os
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
import logging

logger = logging.getLogger("oxiverse.api")
logging.basicConfig(level=logging.INFO)

from app.config import settings
from app.db import SessionLocal, init_db
from app import models
from app.rendering.qr import qr_png_bytes
from app.schemas import (
    CertificateSummary,
    IssueRequest,
    RevokeRequest,
    SuspendRequest,
    VerificationResult,
    InternsIn,
    InternSummary,
)
from app.security.auth import require_admin, require_admin_flex, require_holder
from app.auth_supabase import get_holder_identity
from app.services import certificate_service as svc

app = FastAPI(title="Oxiverse Certificates API", version="0.1.0")

# Browser (Next.js dev server) -> backend calls. Tighten origin in production.
# CORS origins now include the dev ports (3000/3001) and can be overridden via
# OXI_CORS_ORIGINS (comma-separated) for staging/production.
_cors_origins = [o.strip() for o in (os.environ.get("OXI_CORS_ORIGINS") or "").split(",") if o.strip()]
if not _cors_origins:
    _cors_origins = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    init_db()


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --- Admin: issuance ----------------------------------------------------
@app.post("/admin/certificates", summary="Issue a certificate (admin only)")
def admin_issue(req: IssueRequest, db: Session = Depends(get_db),
                _admin: str = Depends(require_admin)):
    # Artifacts (SVG/PDF) are derived on demand from the Certificate row + signed
    # VC — never persisted to disk. See /download.* routes.
    result = svc.issue_certificate(db, req)
    return {
        "certificate_id": result["certificate_id"],
        "credential_id": result["credential_id"],
        "status": result["status"],
        "verify_url": result["verify_url"],
        "recipient_name": result["recipient_name"],
    }


# --- Public verification (no auth) --------------------------------------
@app.get("/c/{certificate_id}", summary="Public verification page data")
def verify(certificate_id: str, db: Session = Depends(get_db)) -> VerificationResult:
    res = svc.verify_public(db, certificate_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Certificate not found")
    return res


@app.get("/c/{certificate_id}/qr.png", summary="QR PNG for a certificate")
def qr_png(certificate_id: str, db: Session = Depends(get_db)):
    cert = db.query(__import__("app.models", fromlist=["Certificate"]).Certificate).filter_by(
        certificate_id=certificate_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found")
    url = f"{settings.verify_base_url}/c/{certificate_id}"
    return Response(content=qr_png_bytes(url), media_type="image/png")


# --- Admin: lifecycle ---------------------------------------------------
@app.post("/admin/certificates/{certificate_id}/revoke")
def admin_revoke(certificate_id: str, req: RevokeRequest,
                 db: Session = Depends(get_db), _admin: str = Depends(require_admin)):
    ok = svc.revoke_certificate(db, certificate_id, req.reason, req.actor)
    if not ok:
        raise HTTPException(status_code=404, detail="Certificate not found")
    return {"status": "REVOKED", "certificate_id": certificate_id}


@app.post("/admin/certificates/{certificate_id}/suspend")
def admin_suspend(certificate_id: str, req: SuspendRequest,
                  db: Session = Depends(get_db), _admin: str = Depends(require_admin)):
    ok = svc.suspend_certificate(db, certificate_id, req.reason, req.actor)
    if not ok:
        raise HTTPException(status_code=404, detail="Certificate not found")
    return {"status": "SUSPENDED", "certificate_id": certificate_id}


@app.post("/admin/certificates/{certificate_id}/restore")
def admin_restore(certificate_id: str, db: Session = Depends(get_db),
                  _admin: str = Depends(require_admin)):
    ok = svc.restore_certificate(db, certificate_id, "admin")
    if not ok:
        raise HTTPException(status_code=404, detail="Certificate not found")
    return {"status": "ACTIVE", "certificate_id": certificate_id}


# --- Intern account management (admin creates intern accounts) ------------
import secrets as _secrets
import string as _string

_INTERN_PW_ALPHABET = _string.ascii_letters + _string.digits + "!@#%^&*-_=+"


def _gen_intern_password() -> str:
    return "".join(_secrets.choice(_INTERN_PW_ALPHABET) for _ in range(24))


def _write_intern_secret(email: str, pw: str) -> str:
    """Append generated intern creds to the gitignored secrets file. Returns path."""
    from pathlib import Path

    out_dir = Path(__file__).resolve().parent.parent / "scripts" / "secrets"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "initial_admin_passwords.txt"
    line = f"{email}   {pw}   [intern]"
    # Append (don't overwrite) so admin + intern creds coexist.
    with open(out_path, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    return str(out_path)


@app.post("/admin/interns")
def create_intern(body: InternsIn, db: Session = Depends(get_db),
                  _admin: str = Depends(require_admin_flex)):
    """Admin creates an intern: Supabase auth user + Oxiverse profile (usr_… id).

    The generated password is written to a gitignored secrets file and returned
    ONCE in the response (never persisted in the DB). Admin shares it with the
    intern out-of-band.
    """
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise HTTPException(
            status_code=503,
            detail="Supabase not configured; cannot create intern accounts.",
        )
    import requests

    email = body.email.strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="email required")
    # 1. Create the Supabase auth user (service-role key bypasses RLS + allowlist
    #    on the admin API, but we still gate on our own admin auth above).
    pw = _gen_intern_password()
    headers = {
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "apikey": settings.supabase_service_role_key,
        "Content-Type": "application/json",
    }
    r = requests.post(
        f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users",
        headers=headers,
        json={"email": email, "password": pw, "email_confirm": True,
              "user_metadata": {"role": "intern", "display_name": body.name}},
        timeout=30,
    )
    if r.status_code not in (200, 201):
        # 422 often = already exists; surface cleanly.
        raise HTTPException(
            status_code=400,
            detail=f"Supabase user creation failed ({r.status_code}): {r.text[:200]}",
        )
    auth_id = r.json().get("id")
    if not auth_id:
        raise HTTPException(status_code=400, detail="Supabase did not return a user id.")
    # 2. Link a profile with the REAL uuid + a generated usr_… recipient id.
    recipient_user_id = f"usr_{_secrets.token_hex(6)}"
    existing = db.query(models.Profile).filter_by(id=auth_id).first()
    if not existing:
        db.add(models.Profile(
            id=auth_id,
            recipient_user_id=recipient_user_id,
            display_name=body.name,
        ))
    else:
        existing.recipient_user_id = existing.recipient_user_id or recipient_user_id
        existing.display_name = body.name
    db.commit()
    # 3. Audit + persist the generated password (gitignored).
    svc.log_audit(db, "intern.created", None, _admin, {"email": email,
                                                       "recipient_user_id": recipient_user_id})
    secret_path = _write_intern_secret(email, pw)
    return {
        "email": email,
        "recipient_user_id": recipient_user_id,
        "display_name": body.name,
        "password": pw,  # returned ONCE; not stored in DB
        "secret_file": secret_path,
    }


@app.get("/admin/interns", response_model=list[InternSummary])
def list_interns(db: Session = Depends(get_db), _admin: str = Depends(require_admin_flex)):
    """List intern profiles (all profiles linked to auth users)."""
    rows = db.query(models.Profile).order_by(models.Profile.created_at.desc()).all()
    return [
        InternSummary(
            email="",  # never expose email in the listing payload by default
            recipient_user_id=r.recipient_user_id,
            display_name=r.display_name,
            created_at=r.created_at.isoformat() if r.created_at else None,
        )
        for r in rows
    ]


@app.delete("/admin/interns/{recipient_user_id}")
def delete_intern_endpoint(
    recipient_user_id: str,
    db: Session = Depends(get_db),
    _admin: str = Depends(require_admin_flex),
):
    """Delete an intern: cascade-remove their profile + all certificates and
    signed credentials. Best-effort removes the linked Supabase auth user too
    (prod parity) when configured — failures are logged, never fatal."""
    profile = (
        db.query(models.Profile)
        .filter(models.Profile.recipient_user_id == recipient_user_id)
        .first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Intern not found")
    auth_id = profile.id  # Supabase auth.users.id (uuid)
    result = svc.delete_intern(db, recipient_user_id, _admin)
    _maybe_delete_supabase_auth_user(auth_id, recipient_user_id)
    return {
        "deleted": True,
        "recipient_user_id": recipient_user_id,
        "certificates_deleted": result["certificates_deleted"],
    }


def _maybe_delete_supabase_auth_user(auth_id: str, recipient_user_id: str) -> None:
    """Best-effort removal of the Supabase auth user (prod parity).

    Does nothing when Supabase is not configured. Failures are logged but never
    raised — the local DB cleanup above always completes first.
    """
    if not (settings.supabase_url and settings.supabase_service_role_key):
        return
    import requests

    try:
        r = requests.delete(
            f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users/{auth_id}",
            headers={
                "Authorization": f"Bearer {settings.supabase_service_role_key}",
                "apikey": settings.supabase_service_role_key,
            },
            timeout=30,
        )
        logger.info(
            "[INTERN-DELETE] Supabase user %s delete -> %s", auth_id, r.status_code
        )
    except requests.RequestException as e:
        logger.warning("[INTERN-DELETE] Supabase user delete failed: %s", e)


# --- Holder-scoped (RLS) ------------------------------------------------
@app.get("/holder/{recipient_user_id}/certificates", response_model=list[CertificateSummary])
def holder_list(recipient_user_id: str, db: Session = Depends(get_db),
                _uid: str = Depends(get_holder_identity)):
    rows = svc.list_for_holder(db, recipient_user_id)
    return [
        CertificateSummary(
            certificate_id=r.certificate_id,
            credential_id=r.credential_id,
            recipient_name=r.recipient_name,
            certificate_type=r.certificate_type,
            status=r.status,
            issued_at=r.issued_at,
            template_version=r.template_version,
            credential_version=r.credential_version,
        )
        for r in rows
    ]


# --- Holder verification (WebAuthn / passkeys, Phase 6) -------------------
from app.webauthn_service import (
    authentication_options,
    register_credential,
    registration_options,
    verify_holder,
)
from app.auth_supabase import (
    auth_enabled,
    get_current_user,
    require_holder,
    signup_user,
    SupabaseUser,
)


# --- Phase 5: Supabase Auth -------------------------------------------------
class SignupIn(BaseModel):
    email: str
    password: str
    recipient_user_id: str
    display_name: str


@app.get("/auth/status")
def auth_status():
    return {
        "supabase_auth_enabled": auth_enabled(),
        "mode": "supabase" if auth_enabled() else "poc-dev-token",
    }


@app.post("/auth/signup")
def auth_signup(body: SignupIn, db: Session = Depends(get_db)):
    """Create a Supabase auth user + linked Oxiverse profile (real uuid).

    Requires Supabase keys configured. In PoC mode (keys absent) this returns
    503 so the caller knows to configure SUPABASE_* or use the dev token.
    """
    try:
        result = signup_user(body.email, body.password, body.recipient_user_id, body.display_name)
    except HTTPException as e:
        raise e
    return result


@app.get("/auth/me")
def auth_me(user: SupabaseUser = Depends(get_current_user)):
    return {
        "auth_id": user.user_id,
        "recipient_user_id": user.recipient_user_id,
        "email": user.email,
        "display_name": user.profile.display_name if user.profile else None,
    }


class WebAuthnRegisterIn(BaseModel):
    # In auth-enabled mode the server derives identity from the verified JWT
    # (get_holder_identity) and ignores these; they are optional for PoC/legacy.
    recipient_user_id: Optional[str] = None
    recipient_name: Optional[str] = None
    credential: dict  # attestation from @simplewebauthn/browser startRegistration


class WebAuthnLoginIn(BaseModel):
    recipient_user_id: Optional[str] = None
    certificate_id: str
    credential: dict  # assertion from @simplewebauthn/browser startAuthentication


@app.post("/holder/webauthn/register/options")
def holder_register_options(body: dict, user: SupabaseUser = Depends(get_holder_identity)):
    # In Supabase-auth mode the identity comes from the verified JWT (user.recipient_user_id
    # is set). In PoC mode (auth disabled) it falls back to the body value. Either way the
    # JWT wins whenever present, so a real auth session can never be impersonated via the body.
    recipient_user_id = user.recipient_user_id or body.get("recipient_user_id")
    if not recipient_user_id:
        raise HTTPException(status_code=400, detail="recipient_user_id required")
    return registration_options(recipient_user_id, user.email or recipient_user_id)


@app.post("/holder/webauthn/register")
def holder_register(body: WebAuthnRegisterIn, user: SupabaseUser = Depends(get_holder_identity), db: Session = Depends(get_db)):
    # Identity from the verified JWT when auth is enabled; body fallback only in PoC mode.
    recipient_user_id = user.recipient_user_id or body.recipient_user_id
    if not recipient_user_id:
        raise HTTPException(status_code=400, detail="recipient_user_id required")
    try:
        return register_credential(db, recipient_user_id, body.credential)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/holder/webauthn/login/options")
def holder_login_options(body: dict, user: SupabaseUser = Depends(get_holder_identity), db: Session = Depends(get_db)):
    recipient_user_id = user.recipient_user_id or body.get("recipient_user_id")
    if not recipient_user_id:
        raise HTTPException(status_code=400, detail="recipient_user_id required")
    return authentication_options(recipient_user_id, db)


@app.post("/holder/webauthn/login/verify")
def holder_login_verify(body: WebAuthnLoginIn, user: SupabaseUser = Depends(get_holder_identity), db: Session = Depends(get_db)):
    recipient_user_id = user.recipient_user_id or body.recipient_user_id
    if not recipient_user_id:
        raise HTTPException(status_code=400, detail="recipient_user_id required")
    try:
        return verify_holder(db, recipient_user_id, body.certificate_id, body.credential)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# --- Public holder verification (Option B: passkey IS the identity) ------
# No Supabase account required. The verifier opens a certificate (already a
# public resource) and proves control with the recipient's passkey. The server
# derives the recipient from the certificate, scopes the WebAuthn challenge to
# that recipient's passkeys, and verify_holder enforces that the presented
# passkey belongs to the certificate's recipient. Secure because the passkey
# private key never leaves the device and the assertion is cryptographically
# bound to the recipient — there is no account/session to spoof.
@app.post("/holder/webauthn/public/options")
def holder_public_options(body: dict, db: Session = Depends(get_db)):
    certificate_id = body.get("certificate_id")
    if not certificate_id:
        raise HTTPException(status_code=400, detail="certificate_id required")
    cert = db.query(models.Certificate).filter_by(certificate_id=certificate_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found")
    # Scoped challenge: only the recipient's passkeys are allowed credentials.
    return authentication_options(cert.recipient_user_id, db)


@app.post("/holder/webauthn/public/verify")
def holder_public_verify(body: WebAuthnLoginIn, db: Session = Depends(get_db)):
    certificate_id = body.certificate_id
    cert = db.query(models.Certificate).filter_by(certificate_id=certificate_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found")
    # Identity is derived from the certificate, never trusted from the client body.
    recipient_user_id = cert.recipient_user_id
    try:
        return verify_holder(db, recipient_user_id, certificate_id, body.credential)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# --- Downloads ----------------------------------------------------------
@app.get("/admin/certificates/{certificate_id}/download.pdf")
def download_pdf(certificate_id: str, db: Session = Depends(get_db),
                 _admin: str = Depends(require_admin_flex)):
    # Render on the fly from the stored Certificate row + signed VC (no disk cache).
    svg, pdf = svc.render_artifacts(certificate_id, db)
    if not pdf:
        raise HTTPException(status_code=500, detail="PDF generation failed")
    svc.log_audit(db, "credential.downloaded", certificate_id, _admin, {"format": "pdf"})
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={certificate_id}.pdf",
                             "Cache-Control": "no-store"})


@app.get("/admin/certificates/{certificate_id}/download.svg")
def download_svg(certificate_id: str, db: Session = Depends(get_db),
                 _admin: str = Depends(require_admin_flex)):
    # Render on the fly from the stored Certificate row + signed VC (no disk cache).
    svg, pdf = svc.render_artifacts(certificate_id, db)
    if not svg:
        raise HTTPException(status_code=500, detail="SVG generation failed")
    svc.log_audit(db, "credential.downloaded", certificate_id, _admin, {"format": "svg"})
    return Response(content=svg, media_type="image/svg+xml",
                    headers={"Cache-Control": "no-store"})


@app.get("/admin/certificates/{certificate_id}/credential")
def download_credential(certificate_id: str, request: Request, db: Session = Depends(get_db),
                        _admin: str = Depends(require_admin_flex)):
    logger.info("[DL-CRED] cert_id=%r admin=%r origin=%r auth_prefix=%r",
                certificate_id, _admin, request.headers.get("origin"),
                (request.headers.get("authorization") or "")[:25])
    row = db.query(models.Credential).filter_by(certificate_id=certificate_id).first()
    logger.info("[DL-CRED] row found=%s has_json=%s", row is not None,
                bool(row and row.credential_json))
    if not row:
        raise HTTPException(status_code=404, detail=f"Credential not found for {certificate_id!r}")
    svc.log_audit(db, "credential.downloaded", certificate_id, _admin, {"format": "json"})
    return Response(content=row.credential_json, media_type="application/json",
                    headers={"Cache-Control": "no-store"})


@app.get("/health")
def health():
    return {"status": "ok", "issuer": settings.issuer_name}


# --- Admin: auth check + list (for dashboard) ---------------------------
@app.get("/admin/me")
def admin_me(_admin: str = Depends(require_admin)):
    return {"authenticated": True, "role": "admin"}


@app.get("/admin/certificates", response_model=list[CertificateSummary])
def admin_list(db: Session = Depends(get_db), _admin: str = Depends(require_admin)):
    rows = db.query(__import__("app.models", fromlist=["Certificate"]).Certificate).all()
    return [
        CertificateSummary(
            certificate_id=r.certificate_id,
            credential_id=r.credential_id,
            recipient_name=r.recipient_name,
            certificate_type=r.certificate_type,
            status=r.status,
            issued_at=r.issued_at,
            template_version=r.template_version,
            credential_version=r.credential_version,
        )
        for r in rows
    ]


@app.get("/admin/audit")
def admin_audit(limit: int = 100, db: Session = Depends(get_db),
                _admin: str = Depends(require_admin)):
    rows = (
        db.query(__import__("app.models", fromlist=["AuditEvent"]).AuditEvent)
        .order_by(__import__("app.models", fromlist=["AuditEvent"]).AuditEvent.id.desc())
        .limit(min(limit, 500))
        .all()
    )
    return [
        {
            "id": r.id,
            "action": r.action,
            "certificate_id": r.certificate_id,
            "actor": r.actor,
            "detail": r.detail,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
