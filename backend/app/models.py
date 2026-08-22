"""SQLAlchemy ORM models.

Schema follows the frozen data model:

  Profile      -> links Supabase auth user -> Oxiverse recipient identity (usr_...)
  Certificate  -> core record (serial + machine id, status, versions)
  Credential   -> the signed Verifiable Credential JSON (source of truth)
  Revocation  -> revocation state (certificate is NEVER deleted)
  AuditEvent  -> privacy-aware audit trail
  Template    -> certificate visual templates (versioned)
  VerificationSession -> holder-verification challenges (Phase 6)
  Passkey     -> WebAuthn public credential, linked to a recipient (holder)

Sensitive account info (emails, passwords) is intentionally NOT stored here.

Postgres-compatible: every `String` column has an explicit length; long free-text
uses `Text`. Matches `sql/supabase_schema.sql`.
"""
from __future__ import annotations

import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import declarative_base

from app.db import Base


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class Profile(Base):
    """Links a Supabase auth user (auth.users.id) to an Oxiverse recipient id.

    `recipient_user_id` is the public id (usr_…) — never the email.
    """

    __tablename__ = "profiles"

    id = Column(String(64), primary_key=True)  # uuid from auth.users
    recipient_user_id = Column(String(64), unique=True, index=True, nullable=False)
    display_name = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=_now)


class Certificate(Base):
    __tablename__ = "certificates"

    id = Column(Integer, primary_key=True)
    certificate_id = Column(String(64), unique=True, index=True, nullable=False)  # OXI-INT-2026-8F4K29
    credential_id = Column(String(64), unique=True, index=True, nullable=False)   # urn:uuid:...
    recipient_user_id = Column(String(64), ForeignKey("profiles.recipient_user_id"), index=True, nullable=False)  # usr_7H2K...
    recipient_name = Column(String(255), nullable=False)
    certificate_type = Column(String(64), nullable=False)
    issued_at = Column(String(32), nullable=False)
    valid_from = Column(String(32), nullable=False)
    expires_at = Column(String(32), nullable=True)
    status = Column(String(16), default="ACTIVE", nullable=False)  # ACTIVE|SUSPENDED|REVOKED|EXPIRED
    template_version = Column(String(16), default="1.0")
    credential_version = Column(String(16), default="1.0")
    created_at = Column(DateTime, default=_now)


class Credential(Base):
    __tablename__ = "credentials"

    id = Column(Integer, primary_key=True)
    certificate_id = Column(String(64), ForeignKey("certificates.certificate_id"), unique=True, index=True)
    credential_json = Column(Text, nullable=False)  # signed VC (with proof) -> source of truth
    signature = Column(Text, nullable=False)        # proof.proofValue
    created_at = Column(DateTime, default=_now)


class Revocation(Base):
    __tablename__ = "revocations"

    id = Column(Integer, primary_key=True)
    certificate_id = Column(String(64), unique=True, index=True)
    reason = Column(Text)
    revoked_at = Column(String(32))
    revoked_by = Column(String(64))


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True)
    action = Column(String(64), nullable=False)
    certificate_id = Column(String(64), nullable=True, index=True)
    actor = Column(String(64))
    detail = Column(Text)
    created_at = Column(DateTime, default=_now)


class Template(Base):
    __tablename__ = "templates"

    id = Column(Integer, primary_key=True)
    name = Column(String(128))
    version = Column(String(32))
    body = Column(Text)
    created_at = Column(DateTime, default=_now)


class VerificationSession(Base):
    """Holder-verification challenge (Phase 6). The challenge is signed by the
    holder's passkey; verification proves control of the credential."""

    __tablename__ = "verification_sessions"

    id = Column(Integer, primary_key=True)
    certificate_id = Column(String(64), index=True)
    challenge = Column(String(64), nullable=False)
    expires_at = Column(String(32), nullable=False)
    verified_at = Column(String(32), nullable=True)
    holder_user_id = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=_now)


class Passkey(Base):
    """WebAuthn/passkey public credential, linked to a recipient (holder)."""

    __tablename__ = "passkeys"

    id = Column(Integer, primary_key=True)
    recipient_user_id = Column(String(64), ForeignKey("profiles.recipient_user_id"), index=True, nullable=False)  # usr_...
    credential_id = Column(String(255), unique=True, index=True, nullable=False)
    public_key = Column(Text, nullable=False)  # COSE key (base64) for verify
    sign_count = Column(Integer, default=0, nullable=False)
    transports = Column(Text, nullable=True)  # comma-joined
    created_at = Column(DateTime, default=_now)
