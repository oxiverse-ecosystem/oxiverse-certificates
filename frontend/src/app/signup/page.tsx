"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ShieldCheck, UserPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useAuth } from "@/lib/auth-context";

export default function SignupPage() {
  const router = useRouter();
  const { signUp, enabled } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    setError("");
    setInfo("");
    const res = await signUp(email.trim(), password);
    setBusy(false);
    if (res.ok) {
      setInfo(
        "Account created. Check your email to confirm (if confirmation is on), then sign in."
      );
      setTimeout(() => router.replace("/admin"), 1500);
    } else {
      setError(res.error || "Sign up failed.");
    }
  }

  if (!enabled) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <Card>
          <CardContent className="p-6 text-sm text-slate-500">
            Supabase is not configured. Set NEXT_PUBLIC_SUPABASE_URL and
            NEXT_PUBLIC_SUPABASE_ANON_KEY in .env.local to enable signup.
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-6">
          <ShieldCheck className="mx-auto mb-2 h-8 w-8 text-sky-500" />
          <div className="font-bold tracking-widest text-sky-500 text-xl">OXIVERSE</div>
          <p className="text-slate-500 text-sm mt-1">Create an admin account</p>
        </div>
        <Card>
          <CardContent className="p-6 space-y-4">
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
              placeholder="password (min 8 chars)"
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
              onKeyDown={(e) => e.key === "Enter" && submit()}
            />
            {error && <p className="text-sm text-red-600">{error}</p>}
            {info && <p className="text-sm text-emerald-600">{info}</p>}
            <Button variant="primary" className="w-full" disabled={busy || !email || !password} onClick={submit}>
              <UserPlus className="h-4 w-4" /> Create account
            </Button>
            <p className="text-xs text-slate-400 text-center">
              Already have an account?{" "}
              <a className="text-sky-600 underline" href="/admin">Sign in</a>
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
