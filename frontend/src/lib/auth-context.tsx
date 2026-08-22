"use client";

// Supabase Auth provider for the Oxiverse Certificates frontend (Phase 5).
//
// The backend (FastAPI) is the trust layer and verifies the Supabase-issued JWT
// on every admin/holder call. This provider keeps the Supabase session on the
// client and exposes the access token so api.ts can send it as a Bearer header.
//
// When Supabase env vars are absent, supabaseEnabled() is false and the app
// falls back to the PoC dev admin token (see lib/api.ts).

import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  getSupabase,
  supabaseEnabled,
  supabaseSignIn,
  supabaseSignUp,
  currentAccessToken,
  type AuthResult,
} from "@/lib/supabase";

interface AuthState {
  enabled: boolean;
  user: { id: string; email?: string } | null;
  ready: boolean;
  signIn: (email: string, password: string) => Promise<AuthResult>;
  signUp: (email: string, password: string) => Promise<AuthResult>;
  signOut: () => Promise<void>;
  /** Resolves the current access token (Supabase JWT) or null. */
  token: () => Promise<string | null>;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<{ id: string; email?: string } | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const sb = getSupabase();
    if (!sb) {
      setReady(true);
      return;
    }
    sb.auth.getSession().then(({ data }) => {
      setUser(data.session ? { id: data.session.user.id, email: data.session.user.email } : null);
      setReady(true);
    });
    const { data: sub } = sb.auth.onAuthStateChange((_event, session) => {
      setUser(session ? { id: session.user.id, email: session.user.email } : null);
    });
    return () => sub.subscription.unsubscribe();
  }, []);

  async function signIn(email: string, password: string) {
    const res = await supabaseSignIn(email, password);
    if (res.ok && res.userId) setUser({ id: res.userId, email: res.email });
    return res;
  }

  async function signUp(email: string, password: string) {
    const res = await supabaseSignUp(email, password);
    if (res.ok && res.userId) setUser({ id: res.userId, email: res.email });
    return res;
  }

  async function signOut() {
    const sb = getSupabase();
    if (sb) await sb.auth.signOut();
    setUser(null);
  }

  const value: AuthState = {
    enabled: supabaseEnabled(),
    user,
    ready,
    signIn,
    signUp,
    signOut,
    token: currentAccessToken,
  };

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
