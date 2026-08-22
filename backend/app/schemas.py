"""Pydantic request/response schemas."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class AchievementIn(BaseModel):
    type: str = "Participation"
    title: str
    description: str = ""


class InternshipDetails(BaseModel):
    """Internship-era certificate fields (your Inkscape template's placeholders).

    All optional. Captured into the signed credential's ``oxiverse`` block (never
    email/account data) and rendered into the template. Privacy-safe.
    """

    date_of_joining: Optional[str] = None
    date_of_ending: Optional[str] = None
    duration: Optional[str] = None
    mission_given: Optional[str] = None
    key_contributions: Optional[str] = None
    program: Optional[str] = None


class IssueRequest(BaseModel):
    recipient_id: str  # usr_7H2K...  (NEVER email)
    recipient_name: str
    certificate_type: str = "participation"
    achievement: AchievementIn
    internship: Optional[InternshipDetails] = None
    valid_from: Optional[str] = None  # ISO8601; defaults to now
    expires_at: Optional[str] = None  # ISO8601; None = no expiration
    template_version: str = "1.0"
    credential_version: str = "1.0"
    admin_actor: str = "admin"


class InternsIn(BaseModel):
    """Admin creates an intern account (email + name). Backend generates the
    password and links a Supabase auth user + Oxiverse profile (usr_… id)."""

    email: str
    name: str


class InternSummary(BaseModel):
    email: str
    recipient_user_id: str
    display_name: str
    created_at: Optional[str] = None


class RevokeRequest(BaseModel):
    reason: str = ""
    actor: str = "admin"


class SuspendRequest(BaseModel):
    reason: str = ""
    actor: str = "admin"


class VerificationResult(BaseModel):
    certificate_id: str
    credential_id: str
    status: str
    signature_valid: bool
    recipient_name: str
    achievement_title: str
    issuer_name: str
    issued_at: str
    expires_at: Optional[str]
    revoked_at: Optional[str]
    revocation_reason: Optional[str]
    # Compliance / transparency fields (Phase 7).
    cryptosuite: Optional[str] = None
    issuer_did_key: Optional[str] = None
    contexts: Optional[list[str]] = None


class CertificateSummary(BaseModel):
    certificate_id: str
    credential_id: str
    recipient_name: str
    certificate_type: str
    status: str
    issued_at: str
    template_version: str
    credential_version: str
