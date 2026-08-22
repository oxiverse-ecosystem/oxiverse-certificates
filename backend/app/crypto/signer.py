"""Issuer cryptographic signer.

ROOT OF TRUST for the whole credential system.

Design:
- Ed25519 (EdDSA, RFC 8037) keypair.
- Issuer identity is a `did:key` derived from the public key (multicodec 0xed01
  + raw key, base58btc per the did:key method).
- Credentials are canonicalized with RFC 8785 JCS before signing, so signing is
  byte-stable and verifiable by any compliant verifier.
- The proof object is shaped like W3C Data Integrity `Ed25519Signature2020`.

The private key NEVER enters the database and is NEVER sent to the client.
It lives in a protected server-side file (`issuer_key.pem`). For production,
implement a `KmsSigner` that satisfies the same `IssuerSigner` interface so the
raw key stays inside an HSM/KMS (see `sign()` docstring).
"""
from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Protocol

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.config import settings

# did:key multicodec prefix for Ed25519 public keys: 0xed 0x01
_ED25519_MULTICODEC = b"\xed\x01"

_BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _b58encode(data: bytes) -> str:
    n = int.from_bytes(data, "big")
    chars = []
    while n > 0:
        n, rem = divmod(n, 58)
        chars.append(_BASE58_ALPHABET[rem])
    out = "".join(reversed(chars))
    pad = 0
    for b in data:
        if b == 0:
            pad += 1
        else:
            break
    return _BASE58_ALPHABET[0] * pad + out


def _b58decode(s: str) -> bytes:
    n = 0
    for ch in s:
        n = n * 58 + _BASE58_ALPHABET.index(ch)
    out = n.to_bytes((n.bit_length() + 7) // 8, "big")
    pad = 0
    for ch in s:
        if ch == _BASE58_ALPHABET[0]:
            pad += 1
        else:
            break
    return b"\x00" * pad + out


def jcs_canonicalize(obj) -> str:
    """RFC 8785 JSON Canonicalization Scheme (JCS).

    Deterministic byte serialization so signatures are reproducible regardless
    of key ordering. For our credential objects all keys are ASCII, so UTF-16
    code-unit ordering equals code-point ordering.
    """

    def _esc(s: str) -> str:
        out = []
        for ch in s:
            o = ord(ch)
            if ch == '"':
                out.append('\\"')
            elif ch == "\\":
                out.append("\\\\")
            elif o < 0x20:
                out.append("\\u%04x" % o)
            else:
                out.append(ch)
        return "".join(out)

    def _val(v) -> str:
        if v is None:
            return "null"
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, int):
            return str(v)
        if isinstance(v, float):
            return repr(v)
        if isinstance(v, str):
            return '"' + _esc(v) + '"'
        if isinstance(v, dict):
            keys = sorted(v.keys(), key=lambda k: [ord(c) for c in k])
            return "{" + ",".join('"%s":%s' % (_esc(k), _val(v[k])) for k in keys) + "}"
        if isinstance(v, list):
            return "[" + ",".join(_val(x) for x in v) + "]"
        raise TypeError(f"Cannot canonicalize {type(v).__name__}")

    return _val(obj)


class IssuerSigner(Protocol):
    def did_key(self) -> str: ...
    def public_jwk(self) -> dict: ...
    def sign(self, data: bytes) -> bytes: ...


class Ed25519FileSigner:
    """Ed25519 signer backed by a protected PEM file on the server."""

    def __init__(self, key_path: str | None = None):
        self.key_path = Path(key_path or settings.issuer_key_path)
        self._key = self._load_or_generate()

    def _load_or_generate(self) -> Ed25519PrivateKey:
        if self.key_path.exists():
            raw = self.key_path.read_bytes()
            return serialization.load_pem_private_key(raw, password=None)
        key = Ed25519PrivateKey.generate()
        pem = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        self.key_path.parent.mkdir(parents=True, exist_ok=True)
        self.key_path.write_bytes(pem)
        # Restrict file permissions where the OS supports it.
        try:
            os.chmod(self.key_path, 0o600)
        except OSError:
            pass
        return key

    # --- identity -------------------------------------------------------
    def did_key(self) -> str:
        raw_pub = self._key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        multibase = _b58encode(_ED25519_MULTICODEC + raw_pub)
        return "did:key:z" + multibase

    def public_jwk(self) -> dict:
        raw_pub = self._key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        x = base64.urlsafe_b64encode(raw_pub).rstrip(b"=").decode()
        kid = self.did_key().split(":", 2)[-1]  # the z... fragment
        return {
            "kty": "OKP",
            "crv": "Ed25519",
            "x": x,
            "kid": kid,
            "alg": "EdDSA",
        }

    def verification_method_id(self) -> str:
        dk = self.did_key()
        return dk + "#" + dk.split(":", 2)[-1]

    # --- signing --------------------------------------------------------
    def sign(self, data: bytes) -> bytes:
        # PRODUCTION SEAM: replace with KMS/HSM-backed sign() that never
        # exposes the raw private key to this process, e.g.
        #   return kms_client.sign(key_name, data).signature
        return self._key.sign(data)

    # --- verification ---------------------------------------------------
    def verify(self, data: bytes, signature: bytes) -> bool:
        try:
            self._key.public_key().verify(signature, data)
            return True
        except Exception:
            return False


# Module-level singleton (one issuer per process).
_signer: Ed25519FileSigner | None = None


def get_signer() -> Ed25519FileSigner:
    global _signer
    if _signer is None:
        _signer = Ed25519FileSigner()
    return _signer
