# Oxiverse Certificates — Frontend (the "face")

Next.js 16 (App Router) + React 19 + TypeScript + Tailwind v4 + Lucide React.
This is the public + admin UI for the Oxiverse Certificates verifiable-credential
system. The trust layer lives in `../backend` (FastAPI).

## Stack
- **Next.js 16** (App Router, React 19)
- **TypeScript**
- **Tailwind CSS v4** (`@import "tailwindcss";` in `src/app/globals.css`)
- **Lucide React** icons
- shadcn/ui-style components hand-rolled in `src/components/ui` (Button, Card)
- **@simplewebauthn/browser** for holder verification (passkeys)
- **TanStack Query / React Hook Form / Zod / Motion** are on the roadmap; current
  pages use plain `fetch` + React state.

## Run
```bash
npm install
npm run dev            # http://localhost:3000 (or :3001 if 3000 is taken)
```
Config: `NEXT_PUBLIC_API_BASE` in `.env.local` points at the FastAPI backend
(default `http://127.0.0.1:8000`).

## Pages / routes
| Route | Purpose |
|-------|---------|
| `/` | Landing — explains Oxiverse Certificates + compliance. |
| `/verify/[id]` | **Public verification.** Shows certificate status, the `eddsa-jcs-2022` cryptosuite badge, the "W3C VC 2.0 · Open Badges 3.0" compliance badge, and the issuer `did:key`. The **Verify Holder** button opens a passkey modal (Phase 6). |
| `/admin` | Admin login (bearer token in `localStorage`). |
| `/admin/dashboard` | Issue / list / revoke / suspend / restore / download certificates. |

## Two-state verification (UI)
The verify page separates:
- **CERTIFICATE** — authentic + not revoked (server + signature check).
- **HOLDER** — verified via passkey (WebAuthn), distinct from certificate status.

The holder flow: enter your `usr_…` id → `startAuthentication` signs the
server-issued challenge → `holderLoginVerify` returns `holder_verified: true`
with a timestamp. Private key never leaves the device.

## Compliance
The credential signed by the backend is **W3C VC 2.0 + Open Badges 3.0** with the
`eddsa-jcs-2022` Data Integrity cryptosuite. This is proven by
`../backend/tests/ob3_compliance.py` (independent verifier + tamper test), not
asserted by the UI alone.

## Notes
- The Supabase connection (`.env` in backend) is reference-only; `DATABASE_URL`
  is unset so the backend uses SQLite. No Supabase client is wired here yet.
- Admin token is a PoC dev bearer token (`dev-admin-token-change-me`). Production
  replaces this with the Supabase admin JWT + service-role key.
