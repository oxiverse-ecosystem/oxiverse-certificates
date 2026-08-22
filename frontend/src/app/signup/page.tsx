"use client";

import { ShieldCheck } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { useAuth } from "@/lib/auth-context";

export default function SignupPage() {
  const { enabled } = useAuth();
  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-6">
          <ShieldCheck className="mx-auto mb-2 h-8 w-8 text-sky-500" />
          <div className="font-bold tracking-widest text-sky-500 text-xl">OXIVERSE</div>
          <p className="text-slate-500 text-sm mt-1">Account access</p>
        </div>
        <Card>
          <CardContent className="p-6 text-sm text-slate-600 space-y-2">
            <p>
              Sign-up is <strong>invite-only</strong> and restricted to the Oxiverse
              team. Public registration is disabled.
            </p>
            <p>
              If you are a team member, use the credentials you were given and{" "}
              <a className="text-sky-600 underline" href="/admin">sign in here</a>.
            </p>
            {!enabled && (
              <p className="text-xs text-slate-400">
                (Supabase is not configured in this environment.)
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
