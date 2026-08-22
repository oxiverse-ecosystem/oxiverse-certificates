"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { adminCheck, adminLogin } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function AdminLoginPage() {
  const router = useRouter();
  const { enabled, signIn, user, ready } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [devToken, setDevToken] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (user) {
      router.replace("/admin/dashboard");
      return;
    }
    adminCheck().then((ok) => {
      if (ok) router.replace("/admin/dashboard");
    });
  }, [router, user]);

  async function submitSupabase() {
    setBusy(true);
    setError("");
    const res = await signIn(email.trim(), password);
    setBusy(false);
    if (res.ok) router.replace("/admin/dashboard");
    else setError(res.error || "Sign in failed.");
  }

  async function submitDev() {
    setBusy(true);
    setError("");
    const ok = await adminLogin(devToken.trim());
    setBusy(false);
    if (ok) router.replace("/admin/dashboard");
    else setError("Invalid admin token.");
  }

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-6">
          <ShieldCheck className="mx-auto mb-2 h-8 w-8 text-sky-500" />
          <div className="font-bold tracking-widest text-sky-500 text-xl">OXIVERSE</div>
          <p className="text-slate-500 text-sm mt-1">Admin sign in</p>
        </div>
        <Card>
          <CardContent className="p-6 space-y-4">
            {enabled ? (
              <>
                <div className="flex items-center gap-2 text-slate-500 text-sm">
                  <Lock className="h-4 w-4" /> Supabase account
                </div>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@oxiverse.com"
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
                />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="password"
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
                  onKeyDown={(e) => e.key === "Enter" && submitSupabase()}
                />
                {error && <p className="text-sm text-red-600">{error}</p>}
                <Button variant="primary" className="w-full" disabled={busy || !email || !password} onClick={submitSupabase}>
                  Sign in
                </Button>
                <p className="text-xs text-slate-400 text-center">
                  No account?{" "}
                  <a className="text-sky-600 underline" href="/signup">Create one</a>
                </p>
              </>
            ) : (
              <>
                <div className="flex items-center gap-2 text-slate-500 text-sm">
                  <Lock className="h-4 w-4" /> Issuer admin token (PoC mode)
                </div>
                <input
                  type="password"
                  value={devToken}
                  onChange={(e) => setDevToken(e.target.value)}
                  placeholder="admin_api_token"
                  className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
                  onKeyDown={(e) => e.key === "Enter" && submitDev()}
                />
                {error && <p className="text-sm text-red-600">{error}</p>}
                <Button variant="primary" className="w-full" disabled={busy || !devToken} onClick={submitDev}>
                  Sign in
                </Button>
                <p className="text-xs text-slate-400">
                  Backend (FastAPI) is the trust layer. The token is verified server-side.
                </p>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
