"""Pydantic request/response schemas."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class AchievementIn(BaseModel):
    type: str = "Participation"
    title: str
    description: str = ""


class IssueRequest(BaseModel):
    recipient_id: str  # usr_7H2K...  (NEVER email)
    recipient_name: str
    certificate_type: str = "participation"
    achievement: AchievementIn
    valid_from: Optional[str] = None  # ISO8601; defaults to now
    expires_at: Optional[str] = None  # ISO8601; None = no expiration
    template_version: str = "1.0"
    credential_version: str = "1.0"
    admin_actor: str = "admin"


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
