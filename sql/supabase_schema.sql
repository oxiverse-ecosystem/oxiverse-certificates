-- ============================================================================
-- Oxiverse Certificates - Supabase Postgres schema + Row-Level Security
-- ============================================================================
-- Apply in the Supabase SQL editor (or via migration tooling). FastAPI uses the
-- service_role key server-side; the anon key (frontend) is constrained by these
-- RLS policies. Supabase Auth provides the users table (auth.users); our
-- `profiles` table links to it by id.
--
-- PRINCIPLE (frozen): Supabase = infrastructure. Authorization decisions live in
-- the FastAPI service layer. RLS is defense-in-depth on the data layer.
-- ============================================================================

-- 1. Profiles (links Supabase auth user -> Oxiverse recipient identity) ----------
create table if not exists public.profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    recipient_user_id text unique not null,   -- usr_7H2K... (public id, NOT email)
    display_name text not null,
    created_at timestamptz default now()
);

-- 2. Certificates -----------------------------------------------------------------
create table if not exists public.certificates (
    id serial primary key,
    certificate_id text unique not null,
    credential_id text unique not null,
    recipient_user_id text not null references public.profiles(recipient_user_id),
    recipient_name text not null,
    certificate_type text not null,
    issued_at timestamptz not null,
    valid_from timestamptz not null,
    expires_at timestamptz,
    status text not null default 'ACTIVE',     -- ACTIVE|SUSPENDED|REVOKED|EXPIRED
    template_version text default '1.0',
    credential_version text default '1.0',
    created_at timestamptz default now()
);
create index if not exists idx_certificates_recipient on public.certificates(recipient_user_id);
create index if not exists idx_certificates_cid on public.certificates(certificate_id);

-- 3. Credentials (signed VC = source of truth) -----------------------------------
create table if not exists public.credentials (
    id serial primary key,
    certificate_id text unique not null references public.certificates(certificate_id),
    credential_json text not null,
    signature text not null,
    created_at timestamptz default now()
);

-- 4. Revocations (certificate is NEVER deleted) ----------------------------------
create table if not exists public.revocations (
    id serial primary key,
    certificate_id text unique not null,
    reason text,
    revoked_at timestamptz,
    revoked_by text
);

-- 5. Audit events (privacy-aware: no emails/bulk PII) -----------------------------
create table if not exists public.audit_events (
    id serial primary key,
    action text not null,
    certificate_id text,
    actor text,
    detail jsonb,
    created_at timestamptz default now()
);

-- 6. Templates (versioned visual templates) --------------------------------------
create table if not exists public.templates (
    id serial primary key,
    name text,
    version text,
    body text,
    created_at timestamptz default now()
);

-- 7. Verification sessions (holder-challenge, Phase 6) ---------------------------
create table if not exists public.verification_sessions (
    id serial primary key,
    certificate_id text not null,
    challenge text not null,
    expires_at timestamptz not null,
    verified_at timestamptz,
    holder_user_id text,
    created_at timestamptz default now()
);

-- ============================================================================
-- ROW-LEVEL SECURITY
-- ============================================================================
alter table public.profiles enable row level security;
alter table public.certificates enable row level security;
alter table public.credentials enable row level security;
alter table public.audit_events enable row level security;
alter table public.verification_sessions enable row level security;

-- revocations + templates: admin-only via service_role; block anon/authenticated
alter table public.revocations enable row level security;
alter table public.templates enable row level security;

-- Helper: current recipient_user_id from the JWT (set by FastAPI/Supabase Auth)
-- Supabase Auth stores app_metadata; we read recipient id from a claim set by the
-- backend during token minting. For the PoC the FastAPI layer asserts it.

-- profiles: a user reads only their own profile
drop policy if exists profiles_self on public.profiles;
create policy profiles_self on public.profiles
    for select to authenticated
    using (id = auth.uid()::text);

-- certificates: recipient reads only their own
drop policy if exists certificates_holder on public.certificates;
create policy certificates_holder on public.certificates
    for select to authenticated
    using (recipient_user_id = (select recipient_user_id from public.profiles where id = auth.uid()::text));

-- credentials: recipient reads only credentials they own (joined by certificate)
drop policy if exists credentials_holder on public.credentials;
create policy credentials_holder on public.credentials
    for select to authenticated
    using (
        certificate_id in (
            select c.certificate_id from public.certificates c
            join public.profiles p on p.recipient_user_id = c.recipient_user_id
            where p.id = auth.uid()::text
        )
    );

-- verification_sessions: holder sees only their own challenge sessions
drop policy if exists vs_holder on public.verification_sessions;
create policy vs_holder on public.verification_sessions
    for select to authenticated
    using (holder_user_id = (select recipient_user_id from public.profiles where id = auth.uid()::text));

-- audit_events: no direct anon/authenticated reads (admin via service_role only)
drop policy if exists audit_no_client on public.audit_events;
create policy audit_no_client on public.audit_events
    for select to authenticated
    using (false);

-- revocations / templates: blocked for client roles (service_role bypasses RLS)
drop policy if exists revocations_blocked on public.revocations;
create policy revocations_blocked on public.revocations
    for select to authenticated using (false);
drop policy if exists templates_blocked on public.templates;
create policy templates_blocked on public.templates
    for select to authenticated using (false);

-- ============================================================================
-- STORAGE (certificates bucket): private; served via FastAPI verification, not
-- a public bucket. Buckets are created in the Supabase dashboard / storage API.
-- ============================================================================
-- grant usage on schema public to anon, authenticated;
-- (RLS policies above enforce per-row access; bucket policies restrict reads.)
