"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Brand } from "@/components/Brand";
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
    if (!ready) return;
    if (user) {
      router.replace("/admin/dashboard");
      return;
    }
    adminCheck().then((ok) => {
      if (ok) router.replace("/admin/dashboard");
    });
  }, [router, user, ready]);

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
    <div className="min-h-screen oxi-bg-surface flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-6">
          <Brand height={26} className="justify-center" />
          <p className="oxi-text-on-variant text-sm mt-2">Admin sign in</p>
        </div>
        <Card>
          <CardContent className="p-6 space-y-4">
            {!ready ? (
              <p className="text-sm oxi-text-on-variant text-center">Loading…</p>
            ) : enabled ? (
              <>
                <div className="flex items-center gap-2 oxi-text-on-variant text-sm">
                  <Lock className="h-4 w-4" /> Supabase account
                </div>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@oxiverse.com"
                  className="w-full rounded-md border oxi-border-outline px-3 py-2 text-sm outline-none focus:border-[#006a61]"
                />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="password"
                  className="w-full rounded-md border oxi-border-outline px-3 py-2 text-sm outline-none focus:border-[#006a61]"
                  onKeyDown={(e) => e.key === "Enter" && submitSupabase()}
                />
                {error && <p className="text-sm text-red-600">{error}</p>}
                <Button variant="primary" className="w-full oxi-btn-primary" disabled={busy || !email || !password} onClick={submitSupabase}>
                  Sign in
                </Button>
                <p className="text-xs oxi-text-on-variant text-center">
                  Admin access is restricted to the Oxiverse team.
                </p>
              </>
            ) : (
              <>
                <div className="flex items-center gap-2 oxi-text-on-variant text-sm">
                  <Lock className="h-4 w-4" /> Issuer admin token (PoC mode)
                </div>
                <input
                  type="password"
                  value={devToken}
                  onChange={(e) => setDevToken(e.target.value)}
                  placeholder="admin_api_token"
                  className="w-full rounded-md border oxi-border-outline px-3 py-2 text-sm outline-none focus:border-[#006a61]"
                  onKeyDown={(e) => e.key === "Enter" && submitDev()}
                />
                {error && <p className="text-sm text-red-600">{error}</p>}
                <Button variant="primary" className="w-full oxi-btn-primary" disabled={busy || !devToken} onClick={submitDev}>
                  Sign in
                </Button>
                <p className="text-xs oxi-text-on-variant">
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
