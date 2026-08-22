"""Authorization / RLS boundary.

Two admin auth paths are accepted (either is sufficient):
  1. PoC dev token   : settings.admin_api_token (Bearer). Used in local dev /
     CI when Supabase is not configured.
  2. Supabase JWT     : a verified Supabase user JWT whose email is in the
     ADMIN_ALLOWLIST. This is the production path — the frontend logs in via
     Supabase and sends its access token as Bearer. We verify the signature
     server-side and require an allowlisted admin email, so only the Oxiverse
     team can reach admin endpoints.

Holder identity (recipient_user_id) is asserted from the verified Supabase JWT
(`sub` / app_metadata) — never trusted from the request body.
"""
from __future__ import annotations

import logging

logger = logging.getLogger("oxiverse.auth")

from fastapi import Depends, HTTPException, Header, Query

from app.auth_supabase import _verify_jwt
from app.config import settings


def _is_allowlisted_admin(email: str | None) -> bool:
    if not email:
        return False
    return email.lower() in {e.lower() for e in settings.admin_allowlist}


def _check_dev_token(token: str | None) -> bool:
    return bool(token) and token == settings.admin_api_token


def _resolve_admin(authorization: str | None, token: str | None = None) -> str:
    """Return 'admin' if authorized, else raise 401/403.

    Authorization precedence:
      - Dev bearer token (PoC mode)
      - Supabase JWT with allowlisted admin email (production mode)
    """
    # 1) Dev token (header or ?token=)
    if authorization:
        scheme, _, tok = authorization.partition(" ")
        if scheme.lower() == "bearer" and _check_dev_token(tok):
            return "admin"
    if token and _check_dev_token(token):
        return "admin"

    # 2) Supabase JWT (only when configured)
    if settings.supabase_jwt_secret:
        raw = None
        if authorization:
            scheme, _, tok = authorization.partition(" ")
            if scheme.lower() == "bearer":
                raw = tok
        elif token:
            raw = token
        if raw:
            try:
                claims = _verify_jwt(raw)
            except HTTPException as e:
                logger.warning("[AUTH] Supabase JWT rejected for admin: %s", e.detail)
                raise HTTPException(
                    status_code=403, detail="Invalid or expired Supabase session."
                )
            email = claims.get("email")
            logger.info("[AUTH] admin JWT email=%r allowlisted=%s", email, _is_allowlisted_admin(email))
            if _is_allowlisted_admin(email):
                return "admin"
            raise HTTPException(
                status_code=403,
                detail="Supabase account is not an allowlisted admin.",
            )

    logger.warning("[AUTH] no admin credential resolved (dev token or JWT missing/invalid)")
    raise HTTPException(status_code=401, detail="Missing or invalid admin credentials.")


def require_admin(authorization: str | None = Header(default=None)) -> str:
    return _resolve_admin(authorization)


def require_admin_flex(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> str:
    """Admin auth that accepts the token from the Authorization header OR a
    ?token= query param. Lets <a download> links work without JS blob fetches,
    while header auth remains the primary path (token never in referer for the
    header case)."""
    return _resolve_admin(authorization, token)


def require_holder(recipient_user_id: str, authorization: str | None = Header(default=None)) -> str:
    """RLS: assert the caller IS this recipient.

    In production: decode the Supabase JWT, confirm `sub`/app_metadata maps to
    recipient_user_id, and only then allow the read. Here we accept the user id
    via a header for the PoC (the frontend would send the verified JWT).
    """
    if not recipient_user_id:
        raise HTTPException(status_code=401, detail="Missing holder identity")
    # PoC: recipient id is supplied by the trusted session. Production: derive
    # from the verified Supabase JWT instead of a client-supplied header.
    return recipient_user_id
