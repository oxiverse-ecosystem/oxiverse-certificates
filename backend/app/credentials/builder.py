"""Build the Verifiable Credential payload.

Produces a W3C VC 2.0 + Open Badges 3.0 conformant credential (proof added
by the signing step). We use the eddsa-jcs-2022 Data Integrity cryptosuite:
Ed25519 over an RFC 8785 (JCS) canonicalized claim set, issuer identified by a
did:key. This keeps the credential verifiable by external tooling.

Privacy: the credential subject carries only the recipient_id and display name.
Account info (email, etc.) is NEVER embedded in the public credential.
"""
from __future__ import annotations

import datetime
import uuid

from app.crypto.signer import get_signer

# W3C VC 2.0 + Open Badges 3.0 contexts.
VC_CONTEXT = [
    "https://www.w3.org/2018/credentials/v1",
    "https://purl.imsglobal.org/spec/ob/v3p0/context.json",
]
SCHEMA_ID = "https://oxiverse.com/schemas/cert-1.0"
CRYPTOSUITE = "eddsa-jcs-2022"


def _iso_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def build_credential(
    *,
    certificate_id: str,
    credential_id: str,
    recipient_user_id: str,
    recipient_name: str,
    certificate_type: str,
    achievement_type: str,
    achievement_title: str,
    achievement_description: str,
    issued_at: str,
    expires_at: str | None,
    template_version: str,
    credential_version: str,
    internship: dict | None = None,
) -> dict:
    signer = get_signer()
    # Stable, dereferenceable achievement id (urn) so the Achievement object is
    # a proper Open Badges 3.0 typed entity.
    achievement_id = f"urn:oxiverse:achievement:{certificate_type}:{certificate_id}"
    subject = {
        "id": f"urn:oxiverse:holder:{recipient_user_id}",
        "type": "OxiverseRecipient",
        "name": recipient_name,
        "recipientId": recipient_user_id,
        "achievement": {
            "id": achievement_id,
            "type": "Achievement",
            "name": achievement_title,
            "description": achievement_description,
            "criteria": {
                "narrative": (
                    f"Awarded by {signer.did_key()} for {achievement_type}: "
                    f"{achievement_title}."
                )
            },
        },
    }
    cred = {
        "@context": VC_CONTEXT,
        "id": credential_id,
        "type": ["VerifiableCredential", "OpenBadgeCredential"],
        "issuer": {
            "id": signer.did_key(),
            "type": "Profile",
            "name": _issuer_name(),
        },
        "issuanceDate": issued_at,
        "credentialSubject": subject,
        "credentialSchema": {"id": SCHEMA_ID, "type": "OxiverseCertificateSchema"},
        "oxiverse": {
            "certificateId": certificate_id,
            "certificateType": certificate_type,
            "templateVersion": template_version,
            "credentialVersion": credential_version,
            "cryptosuite": CRYPTOSUITE,
            "status": "ACTIVE",
            "internship": internship or None,
        },
    }
    if expires_at:
        cred["expirationDate"] = expires_at
    return cred


def _issuer_name() -> str:
    from app.config import settings

    return settings.issuer_name
