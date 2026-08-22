# Oxiverse Certificates — monorepo root

Privacy-first verifiable credentials system.

```
oxiverse-certificates/
├── backend/     FastAPI "brain" (issuance, Ed25519/VC signing, RLS, admin API)
└── frontend/    Next.js 16 "face" (public verify page + admin dashboard)
```

See backend/README.md and frontend/README.md for run instructions.
Backend default runs on :8000, frontend on :3000 (or :3001 if busy).

Run order: start backend first, then frontend.
