"""Supabase Auth integration (Phase 5).

Supabase is the *identity infrastructure*. It issues JWTs on signup/login; this
module VERIFIES those JWTs server-side and maps them to our `profiles` table.

Two trust boundaries:
  - ANON key  : safe in the frontend (NEXT_PUBLIC_*). Respects RLS.
  - SERVICE ROLE key : server-only, bypasses RLS. Never exposed to the browser.

Verification: Supabase user JWTs are signed with the project JWT secret
(`supabase_jwt_secret`). We decode + verify the signature and expiry, then read
`sub` (= auth.users.id). That id is matched against `profiles.id` for RLS.

PoC fallback: if the Supabase keys are not configured, `get_current_user` raises
a clear 401 and the admin/dev-token paths remain usable. Nothing silently
downgrades security.
"""
from __future__ import annotations

import os
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app import models
from app.config import settings
from app.db import SessionLocal

_bearer = HTTPBearer(auto_error=False)


class SupabaseUser:
    """Verified Supabase user context for the request."""

    def __init__(self, user_id: str, email: Optional[str] = None, profile: Optional[models.Profile] = None):
        self.user_id = user_id  # auth.users.id (uuid)
        self.email = email
        self.profile = profile

    @property
    def recipient_user_id(self) -> Optional[str]:
        return self.profile.recipient_user_id if self.profile else None


def _verify_jwt(token: str) -> dict:
    """Verify a Supabase user JWT and return its claims. Raises on failure.

    Supabase issues tokens in two modes:
      - ES256 (default / asymmetric): signed with the project's private key;
        the public key is published at {supabase_url}/auth/v1/.well-known/jwks.json.
      - HS256 (shared secret): signed with SUPABASE_JWT_SECRET.

    We detect the alg from the (unverified) header and verify with the matching
    key. ES256 uses the JWKS public key; HS256 uses the configured secret.
    """
    if not settings.supabase_jwt_secret and not settings.supabase_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth not configured (set SUPABASE_JWT_SECRET or SUPABASE_URL).",
        )
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid token: {e}")
    alg = header.get("alg")
    try:
        if alg == "ES256":
            jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
            signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["ES256"],
                options={"verify_aud": False},
            )
        elif alg == "HS256":
            if not settings.supabase_jwt_secret:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="HS256 token but SUPABASE_JWT_SECRET not configured.",
                )
            claims = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Unsupported token alg: {alg}",
            )
    except jwt.PyJWTError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid token: {e}")
    if not claims.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing subject.")
    return claims


_jwks_cache: dict[str, object] = {}


def _jwks_client(jwks_url: str):
    """Lazily build + cache a PyJWKClient for the project's JWKS endpoint."""
    from jwt.jwks_client import PyJWKClient

    client = _jwks_cache.get(jwks_url)
    if client is None:
        client = PyJWKClient(jwks_url)
        _jwks_cache[jwks_url] = client
    return client


def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    db: Session = Depends(lambda: SessionLocal()),
) -> SupabaseUser:
    """FastAPI dependency: verify the bearer JWT and load the profile.

    Returns a SupabaseUser. Raises 401 if missing/invalid, or 403 if the user
    has no linked profile (e.g. signed up elsewhere).
    """
    if not creds or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")
    claims = _verify_jwt(creds.credentials)
    user_id = claims["sub"]
    email = claims.get("email")
    profile = db.query(models.Profile).filter_by(id=user_id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No Oxiverse profile linked to this account. Complete signup first.",
        )
    return SupabaseUser(user_id=user_id, email=email, profile=profile)


def require_holder(
    user: SupabaseUser = Depends(get_current_user),
) -> SupabaseUser:
    """Holder endpoints require a verified, profile-linked user."""
    return user


def get_holder_identity(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    db: Session = Depends(lambda: SessionLocal()),
) -> SupabaseUser:
    """Resolve the acting holder identity.

    - If Supabase Auth is ENABLED: require a valid JWT (enforces real identity).
    - If Supabase Auth is DISABLED (PoC): return an anonymous holder so the
      endpoint can fall back to the recipient_user_id supplied in the request
      body. This keeps dev/test flows working without a JWT while never
      downgrading security when auth IS configured.
    """
    if not auth_enabled():
        return SupabaseUser(user_id="poc-anon", email=None, profile=None)
    return get_current_user(creds, db)


def auth_enabled() -> bool:
    return bool(settings.supabase_url and settings.supabase_jwt_secret)


# --- Server-side signup (uses service-role key; bypasses RLS) --------------
def signup_user(email: str, password: str, recipient_user_id: str, display_name: str) -> dict:
    """Create a Supabase auth user + linked Oxiverse profile (real uuid).

    Service-role key is used so the backend can create the user server-side.
    Closed admin allowlist is enforced: only ADMIN_ALLOWLIST emails may be
    created. Public Supabase signup should also be disabled in the dashboard.
    Returns the created auth user dict (includes the uuid `id`).
    """
    if email.lower() not in {e.lower() for e in settings.admin_allowlist}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Signup is restricted to allowlisted admin emails.",
        )
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth not configured (set SUPABASE_URL + service-role key).",
        )
    # 1. Create the auth user via the GoTrue admin API (service-role key).
    import requests

    headers = {
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "apikey": settings.supabase_service_role_key,
        "Content-Type": "application/json",
    }
    try:
        r = requests.post(
            f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users",
            headers=headers,
            json={"email": email, "password": password, "email_confirm": True},
            timeout=30,
        )
    except requests.RequestException as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Supabase unreachable: {e}")
    if r.status_code not in (200, 201):
        # 422 often means "already exists" — surface a clean message.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Supabase signup failed ({r.status_code}): {r.text[:200]}",
        )
    auth_id = r.json().get("id")
    if not auth_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Supabase did not return a user id.")

    # 2. Link a profile with the REAL uuid as id.
    db = SessionLocal()
    try:
        existing = db.query(models.Profile).filter_by(id=auth_id).first()
        if not existing:
            db.add(
                models.Profile(
                    id=auth_id,
                    recipient_user_id=recipient_user_id,
                    display_name=display_name,
                )
            )
        db.commit()
    finally:
        db.close()
    return {"auth_id": auth_id, "recipient_user_id": recipient_user_id, "email": email}
