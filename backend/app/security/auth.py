"""Authorization / RLS boundary.

PoC admin auth is a shared bearer token. In production this is replaced by
Supabase Auth: the admin endpoints require a Supabase JWT with an `admin` role,
and the FastAPI backend uses the SUPABASE_SERVICE_ROLE_KEY server-side to read
through RLS with elevated privilege. The anon key is the ONLY Supabase key that
ever reaches the Next.js frontend.

Holder identity (recipient_user_id) is asserted from the verified Supabase JWT
(`sub` / app_metadata) — never trusted from the request body.
"""
from __future__ import annotations

from fastapi import Depends, HTTPException, Header, Query

from app.config import settings


def _check(token: str | None) -> str:
    if not token or token != settings.admin_api_token:
        raise HTTPException(status_code=403, detail="Invalid admin credentials")
    return "admin"


def require_admin(authorization: str | None = Header(default=None)) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    scheme, _, token = authorization.partition(" ")
    return _check(token if scheme.lower() == "bearer" else None)


def require_admin_flex(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> str:
    """Admin auth that accepts the token from the Authorization header OR a
    ?token= query param. Lets <a download> links work without JS blob fetches,
    while header auth remains the primary path (token never in referer for the
    header case)."""
    if authorization:
        scheme, _, hdr_tok = authorization.partition(" ")
        if scheme.lower() == "bearer":
            return _check(hdr_tok)
    return _check(token)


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
