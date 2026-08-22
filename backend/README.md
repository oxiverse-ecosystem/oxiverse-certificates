# Oxiverse Certificates — Backend (the "brain")

Privacy-first **verifiable-credentials** certificate system. This backend is the
**trust / business-logic layer**. Supabase is *infrastructure* (Postgres + Auth +
Storage); Next.js is the *face*; the cryptographic issuer key is the *root of trust*.

## Standards compliance (proven by tests)

- **W3C Verifiable Credentials 2.0** — `@context` includes
  `https://www.w3.org/2018/credentials/v1`; `type` includes `VerifiableCredential`.
- **Open Badges 3.0** — `@context` includes
  `https://purl.imsglobal.org/spec/ob/v3p0/context.json`; `type` includes
  `OpenBadgeCredential`; `credentialSubject.achievement` is a typed `Achievement`
  with `criteria.narrative`.
- **Cryptosuite: `eddsa-jcs-2022`** — Ed25519 over **RFC 8785 JCS**-canonicalized
  claims, packaged as a W3C Data Integrity `DataIntegrityProof` with
  `proofPurpose: assertionMethod`, `verificationMethod: did:key#…`, and a
  base64url `proofValue`.
- The claims above are asserted and *independently verified* (a verifier that does
  NOT use our own signer) by `tests/ob3_compliance.py`. Do not claim compliance
  without that suite green.

## Stack (frozen)
- **FastAPI** — issuance, signing, verification, RLS enforcement, admin ops,
  WebAuthn / passkey holder verification, audit logging.
- **Supabase (ACTIVE)** — `DATABASE_URL` in `backend/.env` points at Supabase
  Postgres (SSL forced via `sslmode=require`). Tables + RLS DDL in
  `sql/supabase_schema.sql` (applied; RLS enabled on all tables).
  The `apply_rls.py` helper re-applies the policy section idempotently.
- **Next.js (frontend/)** — admin dashboard + public verification page.

## Run (PoC, local)
```bash
python -m venv .venv && . .venv/Scripts/activate
pip install -r requirements.txt
python -m app.main             # or: uvicorn app.main:app --reload
```
DB uses Supabase Postgres when `DATABASE_URL` is set (the default in this repo).
To run fully offline, set `DATABASE_URL=sqlite:///./oxiverse_certs.db`.

## Verify it works
```bash
python tests/e2e.py            # 27 checks: issue/sign/verify/tamper/revoke/RLS/artifacts
python tests/ob3_compliance.py # 18 checks: OB3 structure + independent verify + tamper
python tests/holder_test.py    #  7 checks: WebAuthn holder verification (server-side)
python tests/audit_test.py     #  7 checks: audit logging + revocation history
# TOTAL: 59 passing
```

## API
| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| POST | `/admin/certificates` | admin bearer | Issue (id + VC + sign + SVG/PDF/QR) |
| GET  | `/c/{certificate_id}` | public | Verification data (incl. cryptosuite, issuer did:key, @context) |
| GET  | `/c/{certificate_id}/qr.png` | public | QR image |
| POST | `/admin/certificates/{id}/revoke\|suspend\|restore` | admin | Lifecycle |
| GET  | `/holder/{recipient_user_id}/certificates` | holder (RLS) | Own certs only |
| POST | `/holder/webauthn/register/options` | recipient | Passkey enroll challenge |
| POST | `/holder/webauthn/register` | recipient | Store passkey (COSE pubkey only) |
| POST | `/holder/webauthn/login/options` | recipient | Holder-verify challenge (32B, 2-min TTL) |
| POST | `/holder/webauthn/login/verify` | recipient | Verify assertion → `holder_verified` |
| GET  | `/admin/certificates/{id}/download.{pdf,svg}` | admin | Artifacts |
| GET  | `/admin/certificates/{id}/credential.json` | admin | Signed VC |
| GET  | `/admin/audit` | admin | Audit event log |

## Certificate rendering (visual layer)

The visual template (`app/templates/static/certificate.svg`, authored in
Inkscape) is **separate** from the signed credential data. On issuance:
1. Placeholders (`{{recipient_name}}`, `{{CREDENTIAL_ID}}`, `{{ISSUED_DATE}}`, …)
   are substituted with the credential data.
2. A **true black & white** QR (pure `#000000` on `#FFFFFF`) encoding the tiny
   verify URL is generated with `segno` and the Oxiverse logo is stamped in the
   centre on a clean white chip; it is embedded into the template's `rect49` QR
   box.
3. The composed SVG is rendered to PDF via **Inkscape** (preferred, installed on
   the build machine) with **resvg-py** / **svglib+reportlab** as fallbacks.

This is the Oxiverse "custom" certificate design adopted from the original
standalone generator; the VC engine above is the trust layer. Keeping the
template apart means a redesign (template_version 2.0) never touches the signed
record.

## Cryptography (root of trust)
- **Ed25519 / EdDSA (RFC 8037)** over **RFC 8785 JCS** — NOT homegrown.
- Issuer identity = **`did:key`** derived from the public key.
- Proof = **W3C Data Integrity `DataIntegrityProof` / `eddsa-jcs-2022`**.
- Private key lives in a protected server-side file (`issuer_key.pem`, gitignored).
  Production: implement `KmsSigner` (same `IssuerSigner` interface) so the raw key
  stays in an HSM/KMS. Never commit the key or put it in `.env`/the frontend.

## Holder verification (WebAuthn / passkeys, Phase 6)
Two distinct states, never combined:
- **CERTIFICATE verification** — "is this credential authentic + not revoked?"
- **HOLDER verification** — "has the presenter proven control via their passkey?"

The server issues a 32-byte challenge (TTL 2 min). The holder's authenticator
signs it; the server verifies against the stored COSE public key (passkey private
key never leaves the device). An RLS check ensures a passkey can only verify a
challenge for its own `recipient_user_id`. A `VerificationSession` records the
verified-at timestamp. See `app/webauthn_service.py` and `tests/holder_test.py`.

## Audit logging (Phase 13/17)
`AuditEvent` records `certificate.issued`, `.revoked`, `.suspended`, `.restored`,
`holder.verified`, and `credential.downloaded`. No unnecessary PII — only the
recipient `usr_…` id and minimal metadata. Listed via `GET /admin/audit`.

## Identifiers (two, by design)
- `certificate_id` = `OXI-<TYPE>-<YEAR>-<6ALNUM>` (serial, human-quoted)
- `credential_id`  = `urn:uuid:…` (machine, globally unique)
- Recipients identified by `usr_…` — **never email** in the public credential.

## Phase status
Built & verified: P1 engine, P2 public verify, P3 VC+signing (eddsa-jcs-2022),
P4 ownership/RLS, **P5 Supabase Auth** (JWT verification + signup creating real
profiles, endpoints `/auth/status`, `/auth/signup`, `/auth/me`; holder WebAuthn
endpoints now require a verified session when auth is enabled), P6 WebAuthn
holder-verification, P7 OB3 compliance, P8 admin, P13 audit.
Remaining: P9/P10 UI polish, P14 deploy, and a full W3C VC conformance suite.
