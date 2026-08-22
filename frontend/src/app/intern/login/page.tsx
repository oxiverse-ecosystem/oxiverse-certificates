"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Fingerprint, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useAuth } from "@/lib/auth-context";

export default function InternLoginPage() {
  const router = useRouter();
  const { enabled, signIn, user, ready } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (user) {
      router.replace("/intern");
      return;
    }
  }, [router, user]);

  async function submit() {
    setBusy(true);
    setError("");
    const res = await signIn(email.trim(), password);
    setBusy(false);
    if (res.ok) router.replace("/intern");
    else setError(res.error || "Sign in failed.");
  }

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-6">
          <div className="inline-flex items-center gap-2 text-sky-500 font-bold text-xl tracking-widest">
            OXIVERSE
          </div>
          <p className="text-sm text-slate-500 mt-1">Intern sign in</p>
        </div>
        <Card>
          <CardContent className="p-6 space-y-4">
            <div className="flex items-center gap-2 text-slate-700">
              <Fingerprint className="h-5 w-5 text-sky-500" />
              <span className="font-semibold">Intern Account</span>
            </div>
            <label className="text-sm text-slate-600 block">
              Email
              <input
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="intern@oxiverse.com"
                type="email"
              />
            </label>
            <label className="text-sm text-slate-600 block">
              Password
              <input
                className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                type="password"
              />
            </label>
            {error && <p className="text-sm text-red-600">{error}</p>}
            <Button variant="primary" className="w-full" disabled={busy} onClick={submit}>
              {busy ? "Signing in…" : "Sign in"}
            </Button>
            <p className="text-xs text-slate-400 text-center">
              Use the credentials shared by your Oxiverse admin.
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
