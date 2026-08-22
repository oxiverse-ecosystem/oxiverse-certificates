"""Identifier generation.

Two distinct identifiers (frozen design):

  certificate_id  (serial / human-quoted):  OXI-INT-2026-8F4K29
  credential_id   (machine / globally unique): urn:uuid:<uuid4>

The certificate_id is the serial number humans quote. The credential_id is the
digital identity of the credential record.
"""
from __future__ import annotations

import os
import uuid
from sqlalchemy.orm import Session

from app import models

_ALNUM = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no ambiguous 0/O/1/I
_TYPE_CODES = {
    "intern-participation": "INT",
    "participation": "PART",
    "completion": "COMP",
    "achievement": "ACH",
    "operator": "OP",
    "contributor": "CON",
}


def _random_alnum(n: int) -> str:
    return "".join(_ALNUM[int(os.urandom(1)[0]) % len(_ALNUM)] for _ in range(n))


def _type_code(cert_type: str) -> str:
    return _TYPE_CODES.get(cert_type, cert_type[:3].upper())


def generate_certificate_id(db: Session, cert_type: str, year: int) -> str:
    code = _type_code(cert_type)
    while True:
        cid = f"OXI-{code}-{year}-{_random_alnum(6)}"
        exists = (
            db.query(models.Certificate)
            .filter(models.Certificate.certificate_id == cid)
            .first()
        )
        if not exists:
            return cid


def generate_credential_id() -> str:
    return f"urn:uuid:{uuid.uuid4()}"
