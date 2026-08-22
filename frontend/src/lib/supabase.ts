// Supabase client for the Oxiverse Certificates frontend (Phase 5).
//
// Reads NEXT_PUBLIC_SUPABASE_URL + NEXT_PUBLIC_SUPABASE_ANON_KEY. If either is
// absent, `getSupabase()` returns null and the app falls back to the PoC dev
// admin token (see lib/api.ts). Once you set those env vars in .env.local, real
// Supabase Auth (signup/login/JWT) is active with no code change.

import { createClient, type SupabaseClient } from "@supabase/supabase-js";

const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

let client: SupabaseClient | null = null;

export function getSupabase(): SupabaseClient | null {
  if (!url || !anonKey) return null;
  if (!client) {
    client = createClient(url, anonKey, {
      auth: { persistSession: true, autoRefreshToken: true },
    });
  }
  return client;
}

export function supabaseEnabled(): boolean {
  return Boolean(url && anonKey);
}

export interface AuthResult {
  ok: boolean;
  userId?: string;
  email?: string;
  error?: string;
}

export async function supabaseSignUp(
  email: string,
  password: string
): Promise<AuthResult> {
  const sb = getSupabase();
  if (!sb) return { ok: false, error: "Supabase not configured" };
  const { data, error } = await sb.auth.signUp({ email, password });
  if (error) return { ok: false, error: error.message };
  return { ok: true, userId: data.user?.id, email: data.user?.email ?? email };
}

export async function supabaseSignIn(
  email: string,
  password: string
): Promise<AuthResult> {
  const sb = getSupabase();
  if (!sb) return { ok: false, error: "Supabase not configured" };
  const { data, error } = await sb.auth.signInWithPassword({ email, password });
  if (error) return { ok: false, error: error.message };
  return { ok: true, userId: data.user?.id, email: data.user?.email ?? email };
}

// Returns the current session's access token (to send as Bearer to the backend)
// or null if not signed in / Supabase disabled.
export async function currentAccessToken(): Promise<string | null> {
  const sb = getSupabase();
  if (!sb) return null;
  const { data } = await sb.auth.getSession();
  return data.session?.access_token ?? null;
}
