"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { adminCheck, adminLogin } from "@/lib/api";

export default function AdminLoginPage() {
  const router = useRouter();
  const [token, setToken] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    adminCheck().then((ok) => {
      if (ok) router.replace("/admin/dashboard");
    });
  }, [router]);

  async function submit() {
    setBusy(true);
    setError("");
    const ok = await adminLogin(token.trim());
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
            <div className="flex items-center gap-2 text-slate-500 text-sm">
              <Lock className="h-4 w-4" /> Issuer admin token
            </div>
            <input
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="admin_api_token"
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
              onKeyDown={(e) => e.key === "Enter" && submit()}
            />
            {error && <p className="text-sm text-red-600">{error}</p>}
            <Button variant="primary" className="w-full" disabled={busy || !token} onClick={submit}>
              Sign in
            </Button>
            <p className="text-xs text-slate-400">
              Backend (FastAPI) is the trust layer. The token is verified server-side
              and never sent to Supabase.
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
